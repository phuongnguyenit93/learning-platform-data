# Propagating Stop Signals from a Service or Container to the Application

A Netty process usually runs inside an OS service or container. When an operator deploys a new version, deletes a container, or stops a service, the platform sends a signal requesting the process to terminate. The application must catch that signal, stop accepting new work, finish in-flight requests within a bounded time, close connections, and release Netty resources.

This process is called *graceful shutdown*. Simply terminating the JVM as soon as a signal arrives can drop responses mid-write, leave transactions incomplete, and fail to close resources such as `EventLoopGroup` or connections to other services properly. Conversely, waiting indefinitely on a hung request can cause the container to be force-killed, wasting the entire wait window.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, you must understand the full path from OS or container signals to the application lifecycle, and then coordinate that lifecycle with `Channel`, active connections, and `EventLoopGroup`.

## 1. How Do Stop Signals Enter the Process?

On Linux, service managers or container runtimes typically send `SIGTERM` to the main process to request termination. When a user presses Ctrl+C in a terminal, the process normally receives `SIGINT`. In the JVM, these two signals initiate Java's shutdown sequence and invoke registered shutdown hooks.

A shutdown hook is a thread registered via `Runtime.getRuntime().addShutdownHook(...)`. The JVM starts running hooks when normal termination begins, such as from `SIGTERM`, `SIGINT`, or `System.exit(...)`. Hooks can run concurrently; execution order among multiple hooks is not guaranteed. Therefore, the application should use a single shutdown coordinator to control resource-closing order.

`SIGKILL` behaves differently. The OS terminates the process immediately and the JVM gets no chance to run shutdown hooks. Hardware failures, being killed by the OS OOM killer, or calling `Runtime.halt(...)` can also prevent cleanup from running. Hence, shutdown hooks enable orderly exit in normal cases; they do not replace durable state persistence, transaction confirmation, or post-crash job recovery mechanisms.

### Common Signals

| Event | Meaning to the Application | Can Shutdown Hooks Run? |
|---|---|---|
| `SIGTERM` | Platform requests orderly process termination | Yes |
| `SIGINT` | User requests stop, usually via Ctrl+C | Yes |
| `SIGKILL` | OS force-terminates the process | No |
| Container graceful termination timeout expires | Runtime force-terminates still-running process | No, if the final step is `SIGKILL` |

### Role of PID 1 in Containers

In containers, stop signals are typically sent to PID 1. If Java is the main process, the JVM receives the signal directly. If a shell script or shell-form launch command occupies PID 1 and spawns Java as a child process, the shell may not forward signals as the application expects. The container runtime has then sent `SIGTERM`, yet the JVM may never receive it to run shutdown hooks.

Prefer exec form in Dockerfiles:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

If a launch script is required, use `exec` to replace the shell with the JVM:

~~~sh
#!/bin/sh
exec java -jar app.jar
~~~

When a container manages multiple child processes, a tiny init process such as `tini` can handle signal forwarding and child reaping. Regardless of the approach, verify the actual PID 1 and test that the JVM receives `SIGTERM`.

### Container Termination Grace Period

Container orchestration platforms typically grant a graceful termination window. Within that period, the application is allowed to stop cleanly. When the deadline expires, the runtime can send `SIGKILL`. In Kubernetes, `terminationGracePeriodSeconds` bounds Pod termination; a `preStop` hook, if configured, also consumes time out of this budget. The application must complete draining and close resources before the deadline expires.

When a Pod is deleted, endpoint and readiness status are also updated so load balancers stop routing new traffic to the Pod. This update takes time to propagate. The application should still actively flip readiness to not-ready as soon as shutdown starts, rather than assuming every load balancer stops sending traffic instantaneously.

## 2. Shutdown Lifecycle Model in a Netty Application

A controllable shutdown flow can be modeled with four states:

~~~text
RUNNING -> DRAINING -> STOPPING -> TERMINATED
~~~

- **RUNNING:** accepts connections and processes requests normally.
- **DRAINING:** readiness switches to not ready; the application stops accepting new work and waits for accepted work to finish.
- **STOPPING:** closes remaining channels, stops executors, and releases resources.
- **TERMINATED:** application-managed resources have closed or wait deadlines have expired.

State transitions must be idempotent. An application may receive stop requests from a shutdown hook, a framework lifecycle callback, or an admin endpoint. If these sources invoke the same resource-closing routine, the application must never close the same set of resources multiple times across independent threads. Use a shared coordinator and an atomic state flag so the sequence starts only once. If multiple callers need to await the same result, the coordinator should share one completion future across all callers.

A suitable sequence for a Netty server consists of:

1. Transition the application to `DRAINING` and mark readiness not ready.
2. Stop schedulers, producers, or consumers that could generate new work.
3. Close the server listening channel to stop accepting new TCP connections.
4. Reject new requests on existing connections while waiting for running requests to finish within a time limit.
5. Close child channels and application-managed client channels.
6. Call `shutdownGracefully(...)` on `EventLoopGroup`s and await termination futures.
7. Close remaining executors, timers, pools, and exporters in application dependency order.

Steps can be adjusted for specific architectures, while preserving the principle: stop creating new work, finish or bound running work, close channels, and only then stop event loops serving those channels.

## 3. Stopping New Work and Draining Running Requests

Closing the listening channel only prevents new connections to the server socket. It does not automatically terminate all already-accepted child connections. An HTTP keep-alive connection can keep sending requests; an HTTP/2 connection can open new streams; a WebSocket or custom-protocol connection can continue exchanging data. Thus, the application needs an admission control mechanism at the request-handling layer.

Upon transitioning to `DRAINING`, handlers should reject new requests according to protocol rules. With HTTP/1.1, the application can return a temporary service-unavailable error and request connection closure after the response. With HTTP/2, send GOAWAY to tell the peer not to open new streams. With WebSocket or custom protocols, use an appropriate close message or rejection status. Requests already accepted prior to the state transition are allowed to complete within the drain deadline.

To drain accurately, count requests accepted but not yet finished. Checking state and incrementing the counter must be logically atomic. If a handler checks `accepting == true`, then shutdown flips state to false, and then the handler increments the counter, the shutdown thread may see zero and close resources prematurely. A brief lock guarding both the check and increment is a simple way to avoid this race condition.

Example of a request admission gate:

~~~java
final class RequestGate {
    private final Object monitor = new Object();
    private boolean accepting = true;
    private int inFlight;

    boolean tryEnter() {
        synchronized (monitor) {
            if (!accepting) {
                return false;
            }
            inFlight++;
            return true;
        }
    }

    void beginDrain() {
        synchronized (monitor) {
            accepting = false;
        }
    }

    void leave() {
        synchronized (monitor) {
            if (inFlight <= 0) {
                throw new IllegalStateException("Unbalanced request completion");
            }
            inFlight--;
            if (inFlight == 0) {
                monitor.notifyAll();
            }
        }
    }

    boolean awaitDrained(Duration timeout) throws InterruptedException {
        long deadline = System.nanoTime() + timeout.toNanos();
        synchronized (monitor) {
            while (inFlight > 0) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    return false;
                }
                TimeUnit.NANOSECONDS.timedWait(monitor, remaining);
            }
            return true;
        }
    }
}
~~~

Handlers call `tryEnter()` before beginning processing. If it returns false, the handler sends a protocol-appropriate rejection response. If it returns true, the handler must call `leave()` exactly once when work ends. For asynchronous processing, completion should include writing the response to the channel: attach a listener to the `ChannelFuture` returned by `writeAndFlush(...)` and decrement the counter once the write finishes. Every error, timeout, or cancellation branch must also release the acquired slot; otherwise, drain can wait all the way until timeout.

Never wait for drain by polling with repeated `Thread.sleep` calls. Monitors, conditions, or futures let the coordinating thread wake up when the counter changes. This wait must execute on a shutdown thread or dedicated lifecycle executor, never blocking a Netty EventLoop.

## 4. Closing Channels and Stopping EventLoopGroups

Netty distinguishes the server channel from child channels. The server channel represents the listening socket; each accepted TCP connection creates a child channel. Calling `serverChannel.close()` stops accepting new connections, which does not mean all child channels have closed. To track and close active connections, manage them with a `ChannelGroup`.

For example, add every accepted socket to a group during pipeline initialization:

~~~java
private final ChannelGroup childChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Inside the server's ChannelInitializer:
@Override
protected void initChannel(SocketChannel channel) {
    childChannels.add(channel);
    channel.pipeline().addLast(new ApplicationHandler(requestGate));
}
~~~

`ChannelGroup` is also useful for closing outbound client connections if managed in a dedicated group. Once drain finishes or the deadline expires, call `childChannels.close()` and await the `ChannelGroupFuture`. Processed responses should finish writing before closing channels; if the deadline expires, record how many requests were force-terminated so they can be investigated.

After channels are closed, stop the `EventLoopGroup`s owning them. `shutdownGracefully(quietPeriod, timeout, unit)` initiates asynchronous shutdown and returns a future. Within `quietPeriod`, Netty waits for no new tasks to be submitted; if new tasks arrive, the quiet window can reset. `timeout` caps the shutdown duration. Choose these values based on the container's remaining time budget.

The example below illustrates resource-closing order in a coordinator running on its own thread. Fields `bossGroup`, `workerGroup`, `serverChannel`, `childChannels`, and `requestGate` are initialized by the server; pipeline setup is omitted to focus on lifecycle:

~~~java
enum State {
    RUNNING, DRAINING, STOPPING, TERMINATED
}

private final AtomicReference<State> state =
        new AtomicReference<>(State.RUNNING);

void shutdown(Duration drainLimit) throws InterruptedException {
    if (!state.compareAndSet(State.RUNNING, State.DRAINING)) {
        return;
    }

    requestGate.beginDrain();
    try {
        Channel listener = serverChannel;
        if (listener != null) {
            listener.close().syncUninterruptibly();
        }

        boolean drained = requestGate.awaitDrained(drainLimit);
        if (!drained) {
            log.warn("Drain deadline reached; closing remaining channels");
        }
    } finally {
        state.set(State.STOPPING);
        childChannels.close().awaitUninterruptibly();

        Future<?> bossStop =
                bossGroup.shutdownGracefully(1, 5, TimeUnit.SECONDS);
        Future<?> workerStop =
                workerGroup.shutdownGracefully(1, 5, TimeUnit.SECONDS);

        bossStop.syncUninterruptibly();
        workerStop.syncUninterruptibly();
        state.set(State.TERMINATED);
    }
}
~~~

This snippet is a coordination skeleton; applications must add appropriate logging, closing of client channels, stopping of producers, and error handling. `drainLimit`, quiet period, and event loop timeout must be configured to fit actual budgets. `finally` guarantees channel and event loop closing steps still execute if the thread waiting on drain is interrupted. Call this method from a shutdown hook or lifecycle thread, never from a handler running on an EventLoop.

Never call `sync()`, `await()`, or wait on a `CountDownLatch` on the EventLoop that needs to run callbacks to complete the close operation. If an EventLoop blocks waiting on a future that only that EventLoop itself can complete, the application can deadlock or encounter `BlockingOperationException`. Let a coordinating thread outside the EventLoop await the future.

## 5. Wiring the Shutdown Hook to Application Lifecycle

For a standalone Netty application, register a shutdown hook after creating the server:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        server.shutdown(Duration.ofSeconds(25));
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
}, "netty-shutdown"));
~~~

The hook should only coordinate the stop procedure defined by the application. Avoid placing full business logic inside the hook or registering multiple independent hooks closing the same resource. If the application uses Spring Boot or a framework with its own lifecycle callbacks, integrate into the framework's stop mechanism and let the JVM shutdown hook serve as the final trigger per framework lifecycle. Regardless of mechanism, stop logic should be idempotent and time-bounded.

Never call `System.exit(...)` inside a shutdown hook to force JVM exit; the JVM is already shutting down and starting another exit can cause unpredictable behavior. Nor should you rely on execution order between multiple hooks to keep a pool alive for another hook. Place ordered steps inside one coordinator.

In applications with many resources, closing order must reflect dependencies. For example, stop schedulers and producers first so no more work is generated; wait for running requests and jobs; close Netty channels; stop business executors; finally flush telemetry and close exporters within bounded time. Never close an executor still needed by request-completion callbacks before drain finishes.

## 6. Time Budgets and Behavior on Expiration

Graceful shutdown only helps if the application's wait times fit within the grace period granted by the platform. Total budget can be broken down as:

~~~text
Container grace period
  >= preStop time (if any)
   + readiness propagation / routing removal time
   + request and job drain time
   + channel and EventLoopGroup close time
   + remaining resource close time
   + safety margin
~~~

These intervals may overlap depending on platform and architecture, yet actual total duration must remain less than the termination grace period. For instance, if a container only gets 30 seconds before forced kill, you cannot set a 30-second drain timeout before starting to close event loops. Reserve time for closing channels, shutting down groups, and final steps.

When the drain timeout expires, the application should enter a controlled forced-close phase: log remaining request count, close associated channels, stop event loops, and let the process exit before the container deadline. Never wait forever on an unresponsive backend or client. If work must survive across restarts, rely on durable queues, acknowledgements, checkpoints, or idempotent retry mechanisms; never assume a shutdown hook is guaranteed to complete.

In Kubernetes, `preStop` should only be used when an action is needed prior to the process receiving `SIGTERM`, such as calling an admin endpoint to switch to draining state. This hook's execution time still counts against the termination grace period. Avoid adding an arbitrary sleep if readiness and the application's drain flow already handle stopping incoming traffic.

Readiness and liveness also serve distinct purposes. When draining starts, readiness should report not ready to stop new traffic. Liveness should generally stay healthy while the application completes in-flight work; failing liveness too early can cause the platform to restart the process mid-drain. If health endpoints share the server listener, keep in mind that closing the listener renders that endpoint unreachable.

## 7. Testing the Stop-Signal Path

Testing handlers with `EmbeddedChannel` can verify rejecting new requests, handling responses, and closing channels. However, `EmbeddedChannel` does not simulate OS signals, PID 1, or container runtime behavior. Combine unit tests with an integration test running the JVM inside a container.

Scenarios to verify:

| Scenario | Outcome to Verify |
|---|---|
| Stop with no requests | Listener closes, channel group is empty, and event loops terminate |
| Stop with in-flight requests | Requests are allowed to complete within the drain deadline |
| New request arrives on keep-alive channel | Handler rejects per protocol after entering `DRAINING` |
| Many requests finish concurrently | In-flight counter returns cleanly to 0, never negative or stuck |
| Slow backend response | Drain finishes at timeout and logs remaining requests |
| Shutdown called multiple times | Resources are coordinated to close only once |
| Send `SIGTERM` to container | JVM receives signal, runs lifecycle coordinator, and exits before grace period |
| Shell or wrapper as PID 1 | Verify signals are forwarded to the JVM |
| Grace period expires | Container is terminated; application does not assume hooks can still run |

In integration tests, run a request with deterministic processing duration, send `SIGTERM` while that request is running, and inspect state-transition logs. Verify the server stops accepting new connections, the running request completes if within deadline, the process exits with the expected status, and no application-owned Netty threads remain. Repeat with an intentionally hung request to verify timeout behavior.

Record milestones `shutdown.started`, `readiness.disabled`, `listener.closed`, `drain.completed`, `channels.closed`, and `eventloops.terminated` along with per-phase durations. Metrics like remaining in-flight requests, channels closed on expiration, and total shutdown duration distinguish bugs caused by signals not reaching the JVM, stuck drains, or non-terminating executors.

## 8. Common Mistakes

- **Java never receives the signal:** check PID 1, Dockerfile exec form, and how launch scripts invoke the JVM.
- **Closing listener yet old requests continue:** this is expected because accepted child channels still exist; enforce a request-layer gate and manage child channels.
- **Closing EventLoopGroup too early:** response-write callbacks or channel-close operations may not have finished; wait for drain and close channels first.
- **Awaiting futures on the EventLoop:** can block the very thread needed to complete the future; move waiting to the shutdown coordinator.
- **In-flight counter never returns to 0:** check whether every success, error, timeout, and cancellation branch calls `leave()` exactly once.
- **Shutdown hook waits forever:** enforce deadlines for drain and every resource-closing phase; application deadlines must fit inside the platform grace period.
- **Multiple hooks closing the same resources:** consolidate logic into one idempotent coordinator and share completion state.
- **Using hooks as the sole persistence path for critical data:** `SIGKILL` and process crashes skip hooks; persist critical data during normal processing.

When deploying Netty in services or containers, test the entire chain: the platform delivers the signal to the right process, the JVM invokes lifecycle callbacks, the application flips readiness and the admission gate, the server stops accepting new connections, in-flight requests drain within bounds, channels close, and `EventLoopGroup` terminates before the deadline. This chain ensures orderly process exit and makes deployments, scaling, or container replacements far less disruptive to connections.
