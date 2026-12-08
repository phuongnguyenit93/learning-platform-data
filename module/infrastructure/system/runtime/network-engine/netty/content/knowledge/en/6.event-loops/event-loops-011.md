# EventLoop Lag and Detecting Stalled EventLoops

## 1. Why Measure EventLoop Lag?

A Netty server can use non-blocking sockets, accept connections normally, and show moderate average CPU while clients still suffer **latency spikes**. An often-overlooked cause is one or more `EventLoop` threads failing to return in time to handle I/O events: they are held up by blocking handlers, overly long CPU work, deep task queues, GC pauses, or OS scheduling.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, learners build asynchronous clients and servers using `Channel`, `EventLoop`, handler pipelines, codecs, and TCP/UDP; while also controlling `ByteBuf`, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop. Measuring *event-loop lag* ties these concepts into one concrete operational question:

> "An event was ready or a task was due, yet how much extra time did the EventLoop thread wait before actually starting execution?"

**EventLoop lag** is not the sole metric of application latency. It is a signal of **how promptly the I/O loop responds**. When lag climbs, a connection may read slowly, process callbacks late, write late, or trigger timeouts late even when it is doing no heavy work itself.

### Distinguishing Three Latencies

| Metric | Observed interval | Question answered |
| --- | --- | --- |
| **Event-loop scheduling lag** | From when a scheduled task becomes *due* until it actually starts | How long is the EventLoop delayed? |
| **Handler execution time** | From when a handler/callback starts until it yields control | Is the handler holding the thread too long? |
| **End-to-end request latency** | From request start per measurement convention until response/result receipt | How long must the user wait? |

These three numbers are related yet **not interchangeable**. A request can be slow because of DB, business queues, or network even while event loop lag is low. Conversely, a handler holding an event loop long can raise latency for **many other requests**, including ones needing only trivial processing.

## 2. What Work Does an EventLoop Handle?

With Netty 4.x's standard NIO transport, `NioEventLoopGroup` manages multiple `EventLoop`s. A registered `Channel` is normally bound to one event loop; **many channels can share that same event loop**. The loop handles I/O events and tasks submitted to its executor.

~~~text
NioEventLoopGroup
    |
    +-- EventLoop-1 (single thread)
    |      |-- Channel A: TCP read
    |      |-- Channel B: frame decoding
    |      |-- Channel C: writing response
    |      +-- Scheduled tasks / listeners / app-enqueued tasks
    |
    +-- EventLoop-2 (single thread)
           |-- Channel D
           |-- Channel E
           +-- Scheduled tasks ...
~~~

For example, Channel A runs a `channelRead0()` callback for 500 ms on EventLoop-1. During those 500 ms, that thread cannot simultaneously run callbacks for B, C, or scheduled tasks on the same loop. EventLoop-2 can keep running fine, which is why **some connections stall while others remain fast**.

Several common Netty APIs are also dispatched via the channel's event loop/executor:

- `channelRead()`, `channelReadComplete()`, `channelActive()`, `channelInactive()`, and `exceptionCaught()` in the pipeline.
- `ChannelFutureListener`s and channel write/close operations under Netty's execution model.
- Tasks submitted via `eventLoop.execute(...)` or `eventLoop.schedule(...)`.
- Internal processing such as turning socket readiness events into pipeline messages.

**Distinction:** calling `Selector.select()` to wait for I/O while idle is normal Reactor behavior. What increases lag is when work is already due yet the thread cannot return in time to process it—for example because it is waiting on synchronous JDBC or occupied by a long routine.

## 3. How Is Event-Loop Lag Defined and Measured?

Suppose a lightweight task is scheduled periodically to run every 50 ms. We record the **expected execution timestamp** using a monotonic clock:

\[
t_{\text{due}} = t_{\text{scheduled}} + \Delta
\]

When the task actually begins, read the current timestamp:

\[
\text{lag} = \max(0,\ t_{\text{actual}} - t_{\text{due}})
\]

Here `Δ` is the configured delay (for instance, 50 ms). If the task was due at 100 ms but did not run until 470 ms, lag is roughly **370 ms**.

~~~text
Time:         0       50       100         200       300       470 ms
              |--------|---------|----------|---------|---------|
Probe task:           due                                  actual run
                       |<-------- ~420 ms if due=50 -------->|
EventLoop:     [            blocking handler ...              ]
~~~

Actual numbers are also influenced by timer resolution, Netty scheduling details, JVM/JIT, the OS scheduler, GC, and metric collection overhead. That is why this measurement is called **estimated scheduling lag**, not pure socket latency.

### Why Use `System.nanoTime()`?

`System.nanoTime()` is suited for measuring **elapsed intervals**, whereas `System.currentTimeMillis()` is system wall-clock time and can shift when the clock is adjusted. Take the difference between two `nanoTime()` readings; never compare it to epoch timestamps or convert it directly into calendar dates/times.

### Never Look Only at Averages

If 999 probes are delayed by 1 ms and one probe is delayed by 600 ms, the average remains small even though clients just suffered a severe stall. Useful statistics include:

- **Sample count and sampling frequency** per event loop.
- **p50, p95, p99** of lag over a time window.
- **Max lag** in the window: exposes short anomalies easily.
- **Count of samples exceeding thresholds**, e.g. > 50 ms or 100 ms per service target.
- **Per-EventLoop lag**, preventing one stalled loop from being masked by healthy loops.

Always document resolution and observation windows. If a probe runs only once per second, it can miss short stalls that start and end entirely between two probes.

## 4. Why Can Scheduled Tasks Run Late?

| Cause category | Suggestive symptom | How to verify |
| --- | --- | --- |
| **Handler calls blocking I/O** | Event loop thread sits in JDBC, HTTP `send()`, file I/O, `Future.get()` | Thread dumps, Java Flight Recorder (JFR), handler timings |
| **Handler burns CPU too long** | CPU core busy; stacks in compression, crypto, parsing, or compute loops | CPU profiling, JFR, execution-time measurement |
| **Many short tasks back-to-back** | No single slow handler, yet task queue grows and lag drifts up | Measure queue wait, task counts, work lengths |
| **Stop-the-world GC** | Many event loops lag simultaneously, aligning with GC pauses | GC logs, JFR, pause metrics |
| **Thread starved of CPU** | Lag rises with CPU quota/container throttling or host saturation | CPU usage, cgroup throttling, OS scheduler metrics |
| **Lock / contention** | Stacks in monitor/lock/park; multiple threads waiting on same resource | Thread dumps showing lock owners, JFR lock events |
| **Slow synchronous logging** | Many callbacks log to disk/console or hit lock-contended appenders | Logger profiling, testing reduced hot-path logging |
| **Heavy TLS / codec work** | Lag aligns with handshakes, certificates, huge frames, or costly decodes | Handler spans, JFR, frame/payload bounds |

A single incident can combine multiple causes. For example, a slow DB increases in-flight requests, clients time out and retry, and queues swell further; or a GC pause introduces brief lag across all loops simultaneously.

**Never conclude "Netty has a bug" from a high event-loop lag graph alone.** Correlate the measurement with stack traces, thread states, handler durations, and system resources.

## 5. Minimal Example: Measuring EventLoop Lag with a Scheduled Task

The following Java snippet targets **Netty 4.x**. It creates a `NioEventLoopGroup` with one event loop, arms a lightweight probe every 50 ms, and **deliberately** submits a `Thread.sleep(400)` task to the event loop so lag increases visibly.

> `Thread.sleep(400)` in this example is an intentionally injected bug to observe the behavior. Never put this blocking call into a real server handler.

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.util.concurrent.EventExecutor;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class EventLoopLagDemo {
    private static final long PERIOD_NS =
        TimeUnit.MILLISECONDS.toNanos(50);

    private static void armProbe(
            EventExecutor loop, AtomicLong maxLagNanos) {
        // Time when the task should ideally begin.
        long dueNanos = System.nanoTime() + PERIOD_NS;

        try {
            loop.schedule(() -> {
                long lagNanos = Math.max(
                    0L, System.nanoTime() - dueNanos);

                // Record maximum via atomic; never block to log here.
                maxLagNanos.accumulateAndGet(lagNanos, Math::max);

                // Self-reschedule: only one probe pending/running at a time
                // for this event loop.
                if (!loop.isShuttingDown()) {
                    armProbe(loop, maxLagNanos);
                }
            }, PERIOD_NS, TimeUnit.NANOSECONDS);
        } catch (RejectedExecutionException e) {
            if (!loop.isShuttingDown()) {
                throw e;
            }
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        AtomicLong maxLagNanos = new AtomicLong();

        try {
            EventExecutor eventLoop = group.next();
            armProbe(eventLoop, maxLagNanos);

            // DELIBERATELY block the event loop ~400 ms to test detection.
            eventLoop.execute(() -> {
                try {
                    Thread.sleep(400);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            // Wait on main thread; do not block the I/O EventLoop.
            Thread.sleep(1000);

            long worst = maxLagNanos.getAndSet(0L);
            System.out.println(
                "Maximum observed lag (ms): " +
                TimeUnit.NANOSECONDS.toMillis(worst));
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

**Interpreting the output:** max lag will typically be far higher than an idle loop's baseline when the 400 ms blocking task runs. The reading **will not necessarily be exactly 400 ms**, because sleep start time, probe due time, and JVM/OS scheduling vary. Never write tests asserting a rigid exact millisecond number across all machines.

In the example:

1. `armProbe()` computes the expected due time using `System.nanoTime()`.
2. `loop.schedule()` registers a scheduled task on the event loop.
3. When the event loop runs the probe, it subtracts the expected due time from the actual execution time.
4. The probe updates an `AtomicLong`; the `main` thread reads and prints it. Frequent console printing on the event loop itself introduces noise.
5. The probe reschedules itself if the executor is not shutting down.
6. `shutdownGracefully()` stops the group cleanly.

### Limitations of Self-Scheduled Probing

A probe that reschedules itself after each run avoids a storm of "catch-up" tasks after a long stall. However, the new schedule starts **after the previous run completes**. It measures lateness of due turns rather than reconstructing all missed schedule ticks during a long freeze.

To detect when a loop is **currently unresponsive while still blocked**, you need an external watchdog (next section). To track p99, feed samples into a histogram or percentile metric tool; the example above keeps only the maximum.

## 6. Detecting an Active Stall with an External Watchdog

If a probe runs on the stalled event loop, **the probe itself cannot execute** until the loop is freed. Consequently, a "400 ms lag" metric often appears **only after** the stall ends.

An independent watchdog can observe the age of a **heartbeat**:

~~~text
EventLoop-1                          Watchdog thread
    |                                      |
    +-- updates lastTickNanos              |
    |                                      +-- checks now - lastTick
    +-- runs handler                       |
    |   [stuck / long block]               +-- detects stale heartbeat
    |                                      |
    +-- updates heartbeat again            +-- status returns to normal
~~~

Conceptual implementation:

~~~java
// State shared between event loop and watchdog.
AtomicLong lastTickNanos =
    new AtomicLong(System.nanoTime());

// A small task running periodically on the event loop updates:
lastTickNanos.set(System.nanoTime());

// On AN independent watchdog thread, measure:
long ageMs = TimeUnit.NANOSECONDS.toMillis(
    System.nanoTime() - lastTickNanos.get());

// Example alert threshold, not a universal standard.
if (ageMs > 500) {
    reportPotentiallyStalledEventLoop(ageMs);
}
~~~

This is an **illustrative skeleton**: the application must actually schedule heartbeat updates on each event loop, manage the watchdog's lifecycle, and implement `reportPotentiallyStalledEventLoop()`. Never update the heartbeat from an external timer thread, or the watchdog will still see fresh heartbeats while the event loop is frozen.

A stale heartbeat does not prove a handler is blocking: the JVM could be in a stop-the-world GC, the watchdog itself could be starved, the host could lack CPU, or shutdown may have started. Record loop state, GC timelines, and host metrics to reduce false positives.

### When Using Multiple EventLoops

In real servers, attach probes to **every** event loop—never call `workerGroup.next()` once and assume the whole group is healthy. You can iterate over executors in the group:

~~~java
// On the server's Netty EventLoopGroup:
for (EventExecutor executor : workerGroup) {
    armProbe(executor, maxLagForThatLoop(executor));
}
~~~

This skeleton integrates with the earlier example. `maxLagForThatLoop()` is application-defined to supply **separate** metric recorders per executor. Also monitor the boss group, since a stalled boss event loop delays **accepting new connections** even while existing connections on workers look normal.

Keep metric label cardinality tied to event loop/configuration count; never use per-connection IDs as labels on loop lag metrics, as that creates massive cardinality.

## 7. Distinguishing a Stalled EventLoop from Slow Business Requests

Both scenarios produce 500 ms request latency, yet require different fixes:

**Case A — Slow async business logic, healthy event loop**

~~~text
EventLoop receives request
    -> calls async DB
    -> yields control immediately
    -> processes other Channels
    ...
    -> DB callback completes after 500 ms
    -> sends response
~~~

The first request takes 500 ms, yet the event loop keeps accepting and serving other requests. **Event-loop lag remains low**.

**Case B — Blocking business work on the EventLoop**

~~~text
EventLoop receives request
    -> calls synchronous JDBC
    -> holds thread waiting 500 ms on DB
    -> sibling Channels on same loop must wait
    -> sends response and resumes serving
~~~

In Case B, scheduled tasks and callbacks for other channels on the same loop are delayed. When probes come due during that wait, **event-loop lag rises**.

### Placing Measurements at the Right Boundary

You can measure handler execution time with `System.nanoTime()`:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    long started = System.nanoTime();
    try {
        processRequest(request); // Assumed synchronous handling.
    } finally {
        long elapsed = System.nanoTime() - started;
        handlerTimingRecorder.record(elapsed);
    }
}
~~~

This snippet is Java pseudocode: `processRequest()` and `handlerTimingRecorder` are application components. When callbacks may run long, record into a **lightweight, non-blocking** metric collector; never log every message to console or synchronous disk in a loop.

Handler duration pinpoints **specific work holding the event loop**. However, even a 2 ms handler can queue up many times; tens of thousands of short back-to-back tasks can also raise lag. Also observe queue wait, task counts, and traffic volume.

## 8. Places Where the EventLoop Easily Blocks Even When Code "Looks Async"

| Code pattern | Harm | Direction to change |
| --- | --- | --- |
| `Thread.sleep(200)` in `channelRead0()` | Holds event loop, delays other channels | Use timer/`schedule` for delays, never sleep |
| `jdbcStatement.executeQuery()` | Waits synchronously on DB on I/O thread | Bounded worker pool or truly async driver |
| `httpClient.send(...)` | Waits synchronously for HTTP response | Use `sendAsync()` with proper callbacks |
| `future.join()` / `future.get()` | Turns a future into a blocking wait | Composition/listeners; never wait on the loop |
| `channelFuture.sync()` in a handler | May throw `BlockingOperationException` or deadlock | `addListener()`; block only outside the loop when appropriate |
| Parsing files or compressing huge payloads | CPU hogs the loop for long stretches | Bound input sizes; offload measured heavy CPU work |
| Contended `synchronized` blocks | Thread waits on lock | Reduce contention; separate shared state or executors |
| Heavy logging with synchronous appenders | Waits on logger I/O or locks | Non-blocking logging, sampling, log off hot paths |
| Heavy callbacks from "async" APIs | Callback may execute on the I/O thread | Know the callback's executor; offload heavy work |
| `ByteBuf` decoding oversized frames | High CPU/memory; can trigger GC and lag | Frame limits, memory budgets, backpressure |

**Netty does not automatically detect and migrate blocking handlers to workers.** Choosing where handlers run is an architectural responsibility.

In particular, avoid `Thread.sleep()` inside callbacks like `channelActive()`, `exceptionCaught()`, `userEventTriggered()`, write listeners, and timers; they can also run on the I/O event loop.

## 9. Remediation: Freeing the I/O EventLoop While Controlling Capacity

### 9.1. Offload Only Business Work That Must Block

In Netty 4.x, you can attach a business handler to a separate `DefaultEventExecutorGroup`. For example, in `ChannelInitializer.initChannel()`:

~~~java
// Created once for the server lifecycle:
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(8);

// Inside initChannel() for each TCP client:
channel.pipeline()
    .addLast(new LineBasedFrameDecoder(1024))
    .addLast(new StringDecoder(StandardCharsets.UTF_8))
    .addLast(new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessGroup, "business", new BlockingBusinessHandler());
~~~

Here only `BlockingBusinessHandler` runs on an executor from `businessGroup`; lightweight decoders stay on the I/O loop. When stopping the server, shut down `businessGroup.shutdownGracefully()` alongside the I/O groups.

**Offloading lowers event loop lag, yet does not eliminate the blocking work.** If 8 workers take 200 ms per task, ideal capacity is:

\[
\mu \approx \frac{8}{0.2} = 40\ \text{tasks/second}
\]

If 100 tasks/second arrive continuously without limits, the backlog will keep growing. This figure is illustrative, ignoring overhead and uneven distribution.

### 9.2. Bounded Executor for Blocking Work

One way to cap resources is a worker pool with a **bounded queue** and explicit rejection policy:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    8, 8,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

When submitting tasks from a handler, catch `RejectedExecutionException` and handle overload per protocol, such as replying BUSY or pausing reads. Avoid `CallerRunsPolicy` when the caller is an I/O EventLoop, because when the pool fills, **blocking tasks execute directly on the event loop**, reintroducing the exact stall you wanted to fix.

For a handler receiving decoded `String`s, you can use this pattern:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    try {
        businessPool.execute(() -> {
            String result;
            try {
                result = blockingService(request);
            } catch (Exception e) {
                result = "ERROR";
            }
            String response = result + "\n";

            // Return to the handler's executor to write the lightweight reply.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(response);
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.writeAndFlush("BUSY\n");
    }
}
~~~

This is a **code skeleton** inside `SimpleChannelInboundHandler<String>`, not a standalone program: `businessPool` and `blockingService()` are application-provided. The pool must be shut down with the lifecycle. Real systems also need timeouts, write failure handling, closed-channel handling, and cross-request reply ordering. If `ctx.executor()` is shutting down, the completion callback may be rejected; handle cancellation or controlled termination.

For reference-counted `ByteBuf`s, never retain references for worker use after the handler auto-releases them. Copy to an immutable form or balance `retain()`/`release()`, avoiding concurrent reads/writes across threads. `String` in the example avoids that reference-counting requirement.

### 9.3. Prefer Genuinely Non-Blocking APIs When Suitable

If a DB/HTTP/RPC client returns a future **without blocking on the calling thread**, the handler can yield control right away and attach a callback:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    service.fetchAsync(request).whenComplete((result, error) -> {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.writeAndFlush("ERROR\n");
            } else {
                ctx.writeAndFlush(encode(result) + "\n");
            }
        });
    });
}
~~~

This is an illustrative skeleton with application-defined `service` and `encode()`. Never call `join()` right after `fetchAsync()`; doing so blocks the thread. Know which event loop, worker, or client-library thread actually completes the future.

**Heavy CPU work** may still need offloading even when I/O is async. Also never queue unbounded in-flight requests: an async client can still exhaust connection pools, queues, or memory without in-flight caps.

## 10. Backpressure, Write Queues, and Loop Lag

Event-loop lag and backpressure are related, yet measure different pressures:

- `Channel.isWritable()` and `channelWritabilityChanged()` reflect **outbound write-buffer watermarks** on the channel. They do not directly measure whether handlers are blocked or DB worker queues are full.
- `ChannelConfig.setAutoRead(false)` stops Netty from automatically reading more from the channel. Already-decoded frames and queued tasks remain. To cap concurrent operations precisely, manage **in-flight requests** and explicit state.
- TCP has transport-level flow control; applications still need admission control for business processing. With UDP, there is no TCP-like flow control, making datagram limits and overload policies even more critical.

A healthy loop can still have an overloaded worker pool. Conversely, growing write queues or heavy frame decoders can drive loop lag upward. Therefore dashboards need at least **per-loop lag, handler durations/counts, in-flight request counts, and channel writability state**.

### TLS and Codecs Can Also Contribute

`SslHandler` encrypts/decrypts TLS in the pipeline, and handshakes/certificates or large payloads generate CPU load. `ByteBuf`, pooling, and reference counting impact allocation/direct memory and GC. A `ByteBuf` leak or excessive allocation can create memory pressure, lengthen GC pauses, and trigger widespread lag.

If TLS handshakes are slow, measure handshake times and root causes separately; lag alone does not prove TLS is the culprit. If a decoder handles unbounded frames, enforce message size limits before tuning thread counts.

## 11. Workflow for Diagnosing a Real Stall Incident

Suppose dashboards show p99 request latency jumping from 20 ms to 700 ms, alongside a 500 ms max lag alert on one worker event loop.

### Step 1 — Verify Metric Coverage

Confirm probes are attached to **all monitored worker event loops**, sample counts are sufficient, and timestamps are accurate. A single anomalous max reading must be correlated with the time window and traffic; do not assume the entire group is broken.

### Step 2 — Distinguish Localized vs. JVM-Wide Impact

- If **one or a few event loops** show high lag, a handler or task chain is likely holding those specific threads.
- If **nearly all loops lag simultaneously**, examine stop-the-world GC, CPU throttling, host scheduling, and shared components.
- If event-loop lag is low while requests are slow, check DB/HTTP dependencies, business queues, rate limits, or client network paths.

These are investigation priorities, **not absolute conclusions**.

### Step 3 — Capture Thread Dumps and JFR

When high lag recurs, collect thread dumps/JFR while the problem is active if possible. Look for event loop threads sitting in:

~~~text
io.netty.channel.nio.NioEventLoop
  -> ChannelPipeline / user handler
     -> JDBC executeQuery / Future.get / Thread.sleep / ...
~~~

A stack parked in `NioEventLoop.select(...)` when idle is not evidence of a stall; capture timing matters. Thread dumps taken after an incident ends may miss the evidence. JFR helps inspect CPU, allocations, monitors/locks, thread parking, GC, and execution durations over intervals.

### Step 4 — Correlate Against Related Metrics

| Signal | If rising alongside event-loop lag | What else to check |
| --- | --- | --- |
| Handler execution time | Handler may be holding the loop | Specific handler, input sizes, stacks |
| DB/HTTP blocking latency | Thread may be blocked inside callback | Blocking vs. async API, pool saturation |
| Worker queue wait | Offload pool is under-provisioned | Queue length, rejections, concurrency |
| GC pauses | JVM may be pausing multiple loops | Heap/direct memory, allocation rate |
| CPU throttling | JVM lacks CPU time to run loops | Container CPU quota, host load |
| Outbound pending bytes | Slow client or write overload | Watermarks, channel writability |
| Accept latency | Boss event loop may be stalled | Boss lag, backlog, OS limits |

### Step 5 — Fix the Right Place and Verify

If the root cause is JDBC blocking the event loop, move it to a bounded worker pool or use an async driver. If a decoder processes oversized frames, enforce size limits and optimize. If GC is the culprit, fix allocations, memory budgets, and tuning. If host CPU quota is exhausted, revisit deployment sizing.

Re-verify under **the same load pattern**, comparing per-loop event-loop lag, p99 request latency, throughput, memory, and errors. Offloading tasks to workers helps only if it does not create new backlogs or timeouts elsewhere.

## 12. How to Alert Without False Alarms

No single event-loop lag threshold fits every system. For example, a real-time game server has very different tolerances from a batch TCP ingestion service.

A reasonable starting strategy:

- Probe every **50–100 ms**, collecting per-event-loop histograms and max values.
- Alert when **lag exceeds your latency budget** across multiple consecutive windows—for instance, repeated 100 ms spikes in a service targeting much shorter processing times. Numbers are illustrative and must be calibrated to real SLAs.
- Page at higher severity when high lag coincides with rising p99 request latency, timeouts, or backlogs.
- Tag metrics with the ***transport*** in use (NIO/epoll/kqueue), boss/worker role, JVM, instance, and timestamp to isolate issues quickly.

Never probe too aggressively and log every sample on the event loop: monitoring itself can become the bottleneck. Nor should you merge all loops into one shared histogram and hide a single stalled loop.

Max metrics in a window catch spikes easily; p99 needs enough samples. With a 100 ms probe, each loop produces at most roughly 600 samples per minute when healthy; a 1-minute p99 has very different resolution and statistical confidence than a p99 over millions of requests.

## 13. Testing Stall Detection and Remediation

### 13.1. Unit Testing Probes

You can unit-test lag calculation, threshold checks, max accumulation, and metric reporting using simulated time inputs. These checks are far more deterministic than asserting OS timers fire at exact milliseconds.

Example:

~~~text
scheduled at t = 1_000_000 ns
due at       t = 51_000_000 ns
actual at    t = 75_000_000 ns

lag = max(0, 75_000_000 - 51_000_000)
    = 24_000_000 ns = 24 ms
~~~

### 13.2. Testing Multi-Connection Impact

In integration or load tests, configure a server with **one worker EventLoop** so connections share the loop. Send concurrently:

1. Client A invokes a handler that intentionally blocks for 300–500 ms.
2. Client B sends a lightweight `PING` request.
3. Measure B's latency and scheduling lag samples.
4. Move A's handler to a separate executor; repeat under the same load and verify B is far less impacted.
5. Raise traffic until the worker queue nears capacity to verify admission control and timeouts.

Avoid rigid assertions like "lag must equal exactly 300 ms" because OS/JVM timing fluctuates. For reliable stall detection, combine controlled blocking durations, sensible tolerance ranges, multiple iterations, and max observations.

### 13.3. What Does `EmbeddedChannel` Help Test?

`EmbeddedChannel` tests handlers and codecs in memory: it can verify frame decoders, error handling, `ByteBuf` ownership, outbound replies, and some scheduled tasks in tests.

However, **`EmbeddedChannel` does not simulate real Netty NIO EventLoops, real sockets, OS scheduling, GC, or multi-connection load**, so it cannot validate production p99 event-loop lag. Verifying scheduling lag and stalls requires real event loops and, when measuring client impact, real connections.

## 14. Common Mistakes

| Claim or practice | Problem | Better practice |
| --- | --- | --- |
| "Using non-blocking sockets means EventLoops cannot block" | Handlers and callbacks can still block | Audit everything executing on the loop |
| "One high lag reading means a request timed out" | Lag and request latency measure different scopes | Correlate traces, timeouts, and request metrics |
| "Measuring lag with `currentTimeMillis()` is enough" | Wall-clock time can jump | Use `nanoTime()` for elapsed intervals |
| "Monitoring just one worker loop is enough" | Can miss a single stalled loop | Instrument every loop; separate boss and worker |
| "An in-loop probe will alert immediately during a freeze" | The probe must wait for the loop to unfreeze | Add an external watchdog when in-progress stall detection is needed |
| "Late tasks prove a handler is blocking" | GC, CPU quotas, locks, and OS scheduling also cause lag | Use JFR, GC metrics, and thread dumps to verify cause |
| "Raising EventLoop count always fixes it" | Blocking work remains and overhead rises | Offload the right work; bound concurrency |
| "Calling async and then `join()` is still async" | `join()` blocks | Use non-blocking callbacks/composition |
| "Once offloaded, backpressure is unnecessary" | Worker queues can still grow unboundedly | Bound in-flight/queues, add timeouts and rejections |
| "Log every probe sample for debugging" | Logging perturbs timers and can cause new stalls | Collect lightweight metrics; export off-loop |
| "One `EmbeddedChannel` test is sufficient" | Does not test real schedulers or sockets | Add integration and load tests |

## 15. Reasoning Exercises

**Scenario:** A TCP gateway has 8 worker EventLoops and thousands of `Channel`s. A dashboard shows that over 60 seconds, EventLoop #3 had a 600 ms max lag while the other loops stayed under 20 ms. At the same time, many clients timed out sending a message type requiring a DB call.

1. **Why did not all clients time out?** Channels are distributed across multiple event loops. If only EventLoop #3 was held, clients assigned to it were impacted noticeably more.
2. **Does 600 ms lag prove the DB caused it?** Not yet. You need thread dumps/JFR, handler execution times, and DB latency to establish causation.
3. **If a thread dump shows only `NioEventLoop.select()`, can you conclude there is no stall?** No. The incident may have passed before the dump was taken; inspect time-series data and profile while the issue is occurring.
4. **If you move JDBC to an 8-worker pool whose queue grows unboundedly, is the problem solved?** No. The event loop may look healthier while requests still time out in the queue; you need concurrency limits, queue caps, and timeouts.
5. **What if all 8 loops show an 800 ms lag spike during a 750 ms GC pause?** Investigate GC/host-level pauses before blaming one handler; correlate GC logs and JFR.
6. **Can `Channel.isWritable()` accurately measure EventLoop lag?** No. It reflects writability against outbound buffer watermarks, not timer scheduling delay.
7. **Why separate boss loop metrics?** A stalled boss loop slows accepting new connections even while workers process existing connections normally.

### Netty Server Checklist

- [ ] Attach lightweight probes to every monitored EventLoop; tag boss/worker role and transport.
- [ ] Measure with a monotonic clock, keeping sample counts/p95/p99/max over clear windows.
- [ ] Maintain an alerting path independent of the event loop if in-progress stalls must be detected.
- [ ] Collect handler execution time, GC, CPU quota, worker queues, and outbound backlogs for correlation.
- [ ] Never call sleep, blocking JDBC/HTTP, or long `join()`/`get()` on the I/O EventLoop.
- [ ] Offload appropriate work; manage `ByteBuf` across thread transfers; enforce load caps and timeouts.
- [ ] Test on real event loops/sockets to confirm lower lag while preserving codec, TLS, and backpressure correctness.

**Key takeaway:** *Event-loop lag* is how late a task runs once it **becomes due and the EventLoop has not yet been able to run it**. It exposes unresponsiveness of the I/O loop, without automatically naming the culprit. Measure per-loop with lightweight tasks, combine with external watchdogs when needed, correlate handler/GC/CPU/queue signals, then offload or optimize in the right place and verify on a real running Netty server.
