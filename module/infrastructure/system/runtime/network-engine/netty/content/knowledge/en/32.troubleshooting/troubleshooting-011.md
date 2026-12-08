# High CPU from Long Tasks, Tight Loops, or Overload

High CPU in a Netty application often shows up alongside rising latency, timeouts, growing queues, or sluggish connections. However, process CPU percentage alone is not enough to conclude the EventLoop is at fault. A long-running computation on the EventLoop, a loop without an exit condition, a saturated dedicated CPU pool, and request volume exceeding capacity can all produce similar symptoms while requiring different fixes.

This lesson walks through tracing from symptoms to the CPU-consuming thread, identifying the bottleneck task, and choosing a fix aligned with Netty's asynchronous model. The goal is to keep the EventLoop light enough to continue serving Channels while bounding CPU work so the system does not build ever-growing queues under overload.

## 1. Identifying the Right Failure Category

Three groups of root causes are frequently lumped together under "high CPU":

| Group | Common symptoms | Questions to answer |
|---|---|---|
| Long task occupying the EventLoop | One or a few EventLoop threads burn high CPU; multiple Channels on that loop see rising latency together | Which handler, callback, or scheduled task is running too long? |
| Hot loop or futile repeated work | One thread runs almost continuously; stack traces repeat in the same code; retry/poll counts spike abnormally | Are loop exit conditions, progress state, and backoff intervals right? |
| Load exceeding capacity | Many threads busy together; requests arrive faster than they complete; queues and wait times climb continuously | Are admission rate, per-item CPU cost, and concurrency limits balanced? |

One process can suffer multiple categories at once. For instance, rising load swells CPU queues; each request triggers a retry loop; completion callbacks keep running on the EventLoop. Therefore, measure per thread and per processing stage rather than looking only at one aggregate CPU number.

## 2. Understanding the EventLoop's Role

Netty uses an EventLoop to process I/O events and tasks bound to Channels. A Channel is normally registered to a single EventLoop for its entire lifetime. The EventLoop sequentially handles reading data, invoking handlers, writing data, executing submitted tasks, and running scheduled tasks.

This single-threaded sequential model reduces state contention and limits locking needs in the pipeline. In exchange, a slow handler delays every pending piece of work on that same EventLoop. If one EventLoop manages many Channels, a problem on one Channel can slow down all other Channels sharing that loop.

```mermaid
flowchart LR
    A[Channel A] --> L[EventLoop thread]
    B[Channel B] --> L
    C[Channel C] --> L
    L --> R[Read event]
    R --> H[Pipeline handler]
    H --> Q[Task queue]
    Q --> W[Write event]
    H --> X[Overly long CPU task]
    X --> D[Other events must wait]
```

An EventLoop is not a dedicated thread per Channel. Adding Channels therefore does not increase processing threads. Nor should you assume raising the EventLoop thread count will fix a long-blocking handler: it may spread load in some cases, yet it does not make an individual task faster and can increase CPU contention.

## 3. Distinguishing High CPU from a Blocked EventLoop

A blocked EventLoop does not necessarily consume high CPU. `Thread.sleep`, `Future.get`, `CompletableFuture.join`, waiting on locks, synchronous API calls, or synchronous file reads can leave an EventLoop stalled while thread CPU stays low. Conversely, an unbounded computation loop can saturate nearly an entire CPU core continuously without waiting on I/O at all.

Distinguish three metrics:

- **Thread CPU:** actual CPU time consumed by the thread. One thread persistently high suggests computation or a hot loop.
- **Handler wall-clock duration:** total time from handler entry to exit, including wait time. A handler with long wall-clock duration yet low CPU is usually waiting or descheduled.
- **EventLoop lag:** how long a tiny scheduled task waits before the EventLoop executes it. Rising lag indicates the loop is busy, blocked, or starved of CPU by the OS.

Measuring all three together prevents wrong fixes. For example, offloading a synchronous I/O call to an executor frees the EventLoop; yet if the cause is a computation loop on a worker pool, merely shifting threads does not reduce total CPU required.

## 4. Gathering Evidence Before Changing Configuration

Record start time, load level, connection count, request failure rate, p50/p95/p99 latency, throughput, and process CPU. Compare against normal baselines and check whether CPU rose before or after latency climbed. Whenever possible, observe a window long enough to capture trends rather than taking a single sample.

On Linux, inspect per-thread CPU using `top -H -p <pid>` or `pidstat -t -p <pid> 1`. On Windows, use Performance Monitor or corresponding thread/process monitoring tools. Check both user and system CPU: high user CPU usually points to application computation; high system CPU can point to syscalls, the network stack, context switches, or kernel activity.

Capture thread dumps while the issue is active, ideally several times spaced shortly apart. On the JVM, use:

```bash
jcmd <pid> Thread.print -l > thread-1.txt
jcmd <pid> Thread.print -l > thread-2.txt
```

Thread dumps show where threads are at sample time, though a single dump does not prove which thread consumes the most CPU. Correlate native thread IDs (`nid`) in the dump with thread IDs shown by OS tools, converting number bases as needed. Taking multiple samples reveals recurring stack traces and distinguishes actively running threads from waiting ones.

To find hot methods, use Java Flight Recorder (JFR), async-profiler in CPU mode, or an equivalent profiler. JFR shows CPU samples, call stacks, allocations, and GC activity over the same interval. When needed, use `perf top` or `perf record` to inspect native code too. Enable profilers only in ways permitted by the environment and operations policy; weigh tool overhead against baseline load.

## 5. Measuring EventLoop Lag

A useful measurement is periodically scheduling a tiny task onto the EventLoop and recording the delta between expected and actual execution time. If that task is persistently delayed while CPU or queues climb, it signals the EventLoop lacks time to serve new work.

Illustrative skeleton for a simple probe:

```java
EventLoop loop = channel.eventLoop();
long intervalNanos = TimeUnit.MILLISECONDS.toNanos(100);

Runnable[] probe = new Runnable[1];
probe[0] = () -> {
    long now = System.nanoTime();
    long lagNanos = Math.max(0L, now - expectedRunNanos.get());
    eventLoopLag.record(lagNanos, TimeUnit.NANOSECONDS);
    expectedRunNanos.set(now + intervalNanos);
    loop.schedule(probe[0], 100, TimeUnit.MILLISECONDS);
};

expectedRunNanos.set(System.nanoTime() + intervalNanos);
loop.schedule(probe[0], 100, TimeUnit.MILLISECONDS);
```

This is an illustrative skeleton; `expectedRunNanos` and `eventLoopLag` represent application instrumentation. In real implementations, create controlled probes per monitored EventLoop, cancel tasks when the loop or app stops, avoid synchronous logging inside the probe, and avoid scheduling at high frequency when the system is already overloaded. Define the metric consistently: lag is delay relative to the scheduled time, not the execution duration of the probe itself.

Do not draw conclusions solely from pending task counts. A queue can spike during a short burst and drain rapidly; conversely, one long-running handler can stall the loop even when pending task count is small. Combine lag with handler durations, per-thread CPU, and completed tasks per second.

## 6. Finding Overly Long Handlers or Callbacks

Audit the following paths in `channelRead`, `channelReadComplete`, `userEventTriggered`, `write`, `flush`, `exceptionCaught`, `ChannelFuture` callbacks, and scheduled tasks:

- Parsing JSON/XML, decoding, compressing/decompressing, encrypting, regex matching, or handling large files/images.
- Cryptographic math, signatures, checksums, or processing data in large loops.
- Traversing unbounded data structures, sorting large datasets, or repeatedly copying data.
- Calling databases, HTTP clients, filesystems, or other services using synchronous APIs.
- Waiting on `Future`, semaphores, locks, latches, or calling `Thread.sleep`.
- Synchronous logging of large payloads, deep stack traces, or logging inside loops.

Time each meaningful stage: decode, validation, business processing, encode, and write. Use histograms rather than averages alone; p99 can spike sharply while mean latency stays low. When handling multiple request types, group by operation or route, while avoiding metric tags with unbounded cardinality like user IDs.

A handler should quickly perform state checks, verify data ownership, enforce input bounds, and hand heavy work off to an appropriate processor. If a CPU operation is small, bounded, and predictable in runtime, keeping it on the EventLoop can be simpler and faster than switching threads. Base that decision on measurements.

## 7. Identifying Hot Loops

Hot loops typically have few or no wait points, make no state progress, or reschedule themselves too rapidly. Common bug patterns:

```java
// Wrong: no exit condition and no progress.
while (channel.isActive()) {
    if (channel.isWritable()) {
        sendNextChunk();
    }
}
```

```java
// Wrong: retrying continuously when conditions have not changed.
while (!connectionReady()) {
    attemptConnect();
}
```

The first loop burns CPU even when the socket is not writable. The second loop can trigger a connection storm and flood error logs. Fix both by switching to event-driven patterns: send only on writability signals, reconnect only after backoff delays, and exit processing loops when data runs out or a work budget is reached.

Inspect `ByteBuf` read loops closely. If the read index fails to advance, exit conditions are wrong, or invalid input keeps the code repeating at the same offset, the thread can spin indefinitely. Every loop must prove one of the following: it consumed data, reduced remaining work, waits for an external event, or terminates with a controlled error.

## 8. Switching Send Loops to Writability Events

Netty fires `channelWritabilityChanged` whenever a Channel's writable state crosses write buffer watermarks. Producers should stop or throttle when `channel.isWritable()` is `false`, then resume upon the corresponding signal. Never busy-poll `isWritable()` in a loop.

```java
final class OutboundProducer extends ChannelDuplexHandler {
    private final Queue<ByteBuf> pending = new ArrayDeque<>();

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) throws Exception {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    private void drain(ChannelHandlerContext ctx) {
        while (ctx.channel().isWritable() && !pending.isEmpty()) {
            ByteBuf next = pending.poll();
            ctx.write(next);
        }
        ctx.flush();
    }
}
```

This snippet illustrates only the resume-sending condition. Real applications must bound `pending` size, clarify ownership of each `ByteBuf`, release pending buffers on Channel close, and reject or pause producers when the queue hits its limit. `isWritable()` does not automatically bound application-created queues. If producers keep pushing data into `pending` indefinitely, memory still grows even when the send loop stops spinning CPU.

The `pending` queue in the example must be accessed only on the Channel's EventLoop; if another thread produces data, route enqueues to the loop via `ctx.executor().execute(...)`. When the queue can hold many buffers, cap the number of buffers or bytes drained per pass and schedule the next pass so the EventLoop retains time for other events. Even a bounded queue drained completely inside one callback can create a long task.

## 9. Distinguishing Valid Load from Overload

If multiple EventLoops and worker threads burn high CPU together while throughput plateaus and incoming requests keep rising, the system may be accepting more work than it can finish. Common indicators include:

- In-flight requests and wait times climb steadily.
- p95/p99 latency rises before or alongside timeouts.
- Executor queues, pending tasks, and active connections rise continuously.
- CPU hovers near its quota or allocated core limit.
- Reducing incoming traffic lowers latency and queues; raising traffic pushes them right back up.

Do not conclude overload from a brief CPU spike alone. A short burst can be absorbed by finite buffers with rapid recovery. Sustained overload occurs when average arrival rate exceeds service capacity, or when traffic variance pushes queues beyond latency and memory budgets.

## 10. Using a CPU Budget to Estimate Capacity

A simple estimate multiplies completed requests per second by average CPU time per request. For instance, if each request uses 2 ms of CPU and the system must serve 10,000 requests/second, ideal demand is already roughly 20 CPU-seconds per second, excluding overhead, GC, TLS, I/O, and safety margin. This is only an initial estimate; cost variance and contention can lower actual capacity.

Little's Law (`L = λ × W`) relates average work in the system (`L`), completion rate (`λ`), and residence time (`W`). When arrival rate exceeds capacity, `L` and `W` grow rapidly without admission limits. Increasing concurrency when CPU is already saturated usually just builds longer queues.

Compute budgets from actual CPU quotas and cores granted to the container or VM, not host core counts. Check CPU throttling, cpusets, and orchestrator limits. `Runtime.availableProcessors()` reflects processors visible to the JVM, though container settings and JVM versions affect it. Measure in the exact deployment environment.

## 11. Offloading CPU Work from the EventLoop Using a Bounded Executor

Once profiling confirms a CPU-bound stage is too long, offload that stage to a dedicated executor. The executor needs bounded workers and a bounded queue. When capacity runs out, reject or shed work; never mask overload with an unbounded queue.

The example below illustrates a handler allowing only one in-flight request per Channel. `Request` is an immutable DTO holding no reference to the `ByteBuf` auto-released by `SimpleChannelInboundHandler`. This handler assumes it is the sole controller of `AUTO_READ` on the Channel; pipelines with multiple pause mechanisms need a shared read-state coordinator.

```java
interface CpuExecutor {
    void execute(Runnable task);
}

final class BoundedCpuExecutor implements CpuExecutor {
    private final ThreadPoolExecutor pool;

    BoundedCpuExecutor(int workers, int queueCapacity, ThreadFactory threadFactory) {
        this.pool = new ThreadPoolExecutor(
            workers,
            workers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queueCapacity),
            threadFactory,
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    public void execute(Runnable task) {
        pool.execute(task);
    }

    void shutdown() {
        pool.shutdown();
    }
}

final class CpuWorkHandler extends SimpleChannelInboundHandler<Request> {
    private final CpuExecutor cpuExecutor;

    CpuWorkHandler(CpuExecutor cpuExecutor) {
        this.cpuExecutor = cpuExecutor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Request request) {
        // This example allows only one in-flight request on the Channel.
        ctx.channel().config().setAutoRead(false);

        try {
            cpuExecutor.execute(() -> {
                final Response response;
                try {
                    response = calculateWithInputLimits(request);
                } catch (RuntimeException error) {
                    ctx.executor().execute(() -> writeAndResume(ctx, Response.failed()));
                    return;
                }

                ctx.executor().execute(() -> writeAndResume(ctx, response));
            });
        } catch (RejectedExecutionException overloaded) {
            // CPU queue is full: return a controlled error and avoid accepting more immediately.
            writeAndResume(ctx, Response.overloaded());
        }
    }

    private void writeAndResume(ChannelHandlerContext ctx, Response response) {
        if (!ctx.channel().isActive()) {
            return;
        }

        ctx.writeAndFlush(response).addListener(future -> {
            if (ctx.channel().isActive()) {
                ctx.channel().config().setAutoRead(true);
            }
        });
    }
}
```

This is an illustrative skeleton; real code must adapt `Request`/`Response` types, exception mapping, timeouts, and lifecycle to the application. If the request holds data from a `ByteBuf`, copy it into a DTO/byte array before the handler returns, or `retain()` properly and `release()` once after the worker completes. Never pass an auto-released buffer to a worker.

In production code, handle Channel closure before worker completion, executor shutdown, rejected callbacks, and expired request deadlines. Do not re-enable `AUTO_READ` unconditionally if another component still pauses the Channel due to outbound queues, global concurrency caps, or shutdown state. Use a coordinator tracking distinct pause reasons and resume only when all reasons clear.

## 12. Sizing Workers and Queues

CPU-bound pools usually need a worker count close to the core budget available for that workload. No single number fits all applications: EventLoops, GC, TLS, logging, and sibling processes also need CPU. Start with a small pool, measure throughput, p99, CPU throttling, and context switches, and step up or down incrementally.

Queue capacity must derive from wait-time and memory budgets. If a typical task takes 5 ms to serve, a queue of tens of thousands of tasks can make requests miss deadlines even while the pool runs at full speed. Bound queues by task count, bytes, or estimated cost; heavy requests should not count the same as tiny ones.

Avoid blindly using `CallerRunsPolicy` for an executor called from the EventLoop. When the pool fills, that policy runs the CPU task directly on the calling thread—the very EventLoop you are trying to protect. `AbortPolicy` paired with an overload response or admission control is usually far more predictable. If using another policy, prove it never pushes long work back onto the EventLoop.

## 13. Using DefaultEventExecutorGroup When Appropriate

Netty supports binding a handler to an `EventExecutorGroup` when building a pipeline. This detaches the handler from I/O EventLoops while keeping the pipeline's event model:

```java
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(cpuWorkers);

ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast(businessGroup, "bounded-business-handler", businessHandler);
```

This is an option for handlers needing a separate executor. However, understand exact event ordering, executor assignment per handler, executor sharing across Channels, and the CPU cost of the work. Moving a handler to a group does not automatically provide system-wide admission control. If all workers are busy, events can still queue inside the executor. Measure queues, enforce load limits, and manage shutdown.

For CPU-bound logic needing explicit queue capacity and task rejection, a dedicated `ThreadPoolExecutor` usually provides finer policy control. Choose the mechanism based on pipeline requirements and how load must be observed.

## 14. Reducing Work Before Adding Threads

Once hotspots are identified, check whether per-request cost can be lowered:

- Bound frame sizes, element counts, nesting depths, and payload sizes before deep decoding or parsing.
- Avoid parsing or serializing the same data multiple times; reuse immutable results when safe.
- Use algorithms with complexity suited to input sizes and avoid regexes prone to catastrophic backtracking.
- Compute checksums, hashes, or signatures only when required by the protocol; pick optimized implementations and benchmark on real payloads.
- Reduce payload logging and repeated stack traces; apply sampling or rate limits to recurring errors.
- Split huge tasks into chunks with explicit CPU budgets and deadlines; yield control between chunks when appropriate.

Lowering CPU per request often improves throughput, tail latency, and load resilience simultaneously. Adding threads before understanding hotspots can raise context switches, cache misses, and contention without adding real capacity.

## 15. Admission Control and Backpressure

As load nears capacity, decisions to accept more work must happen early. A Netty system can combine:

- Per-Channel and system-wide limits on in-flight requests.
- Bounded queues for executors, outbound producers, and auxiliary work.
- Pausing reads with `AUTO_READ` or demand-driven `read()` when thresholds are crossed.
- Stopping output generation when `channel.isWritable()` returns `false`; resuming on writability changes.
- Rate limiting per client or operation type and rejecting early when budgets are exceeded.
- End-to-end deadlines so CPU is not wasted on requests whose useful time has expired.

Use high/low watermarks to avoid flapping reads on and off around a single threshold. Pause when queues cross the high threshold; resume only after dropping below the low threshold. Enforce a hard cap to bound worst-case memory. When multiple components control reading, a coordinator should track active pause reasons; one component must not re-enable reads while another still requires a pause.

Rejecting early is usually better than letting requests sit in queues and time out. Overload responses should be meaningful to the protocol, with retryability clearly defined. Client retries need exponential backoff, jitter, and retry caps to avoid retry storms.

## 16. Checking EventLoop Thread Counts and CPU Limits

Netty typically chooses the default EventLoop thread count from JVM-visible processors and the `io.netty.eventLoopThreads` property; the common default is roughly twice the processor count. That is a starting default, not an optimal formula for every workload. Container CPU quotas, SMT, Channel counts, TLS usage, and handler CPU all affect the right setting.

You can set the thread count explicitly when constructing `NioEventLoopGroup`, or set the corresponding system property before Netty initializes its defaults. Never change configuration on a live system without baseline measurements. After each change, compare per-EventLoop CPU, lag, throughput, p99, and context switches.

If only one EventLoop is hot, inspect Channel distribution, handlers, and tasks pinned to that loop. If all loops are hot, look at overall load, shared processing costs, or CPU quotas. If EventLoops are idle while worker CPU is hot, focus on the CPU-bound executor. If system CPU is high, inspect the network stack, syscalls, interrupts, context switching, and container limits.

## 17. Distinguishing Application CPU, GC, and Memory Allocation

High object or buffer allocation rates can make GC consume significant CPU. When CPU rises, watch allocation rates, GC pauses, GC counts, GC duration, and GC thread CPU share. If a profiler shows substantial time in allocation or garbage collection, optimizing object lifecycles and intermediate copies can help more than adding EventLoops.

Netty `ByteBuf` uses reference counting. Buffer leaks usually show up as climbing direct memory and leak warnings rather than immediate CPU spikes. Conversely, faulty retain/release, repeated data copies, or constant buffer creation can raise memory management overhead. Audit ownership and copy counts in the pipeline, without holding buffers longer than needed just to dodge allocation.

Never disable GC or switch collectors solely because CPU is high. First verify whether CPU is actually inside GC, then analyze allocation profiles, heap pressure, and latency goals.

## 18. Specific Pipeline Components to Audit

| Component | Symptom or risk | Investigation direction |
|---|---|---|
| Decoder / encoder | Large payloads, excessive copies, prolonged decode loops | Measure bytes/frame, enforce size bounds, profile decode/encode methods |
| Compression | CPU scales with compression ratio or stream count | Measure compression level, input sizes, concurrency, and algorithm |
| TLS | CPU spikes during handshakes or large-payload encryption | Separate handshake from steady-state in measurements; check profiler and TLS settings |
| Logging | CPU and allocations rise when logging payloads or repeated errors | Sample, truncate payloads, reduce formatting and stack traces |
| Timer / scheduled tasks | Many short tasks firing too densely or self-rescheduling immediately | Check periods, task counts, cancellation, and stop conditions |
| Retry / reconnect | Many simultaneous retries without backoff | Add exponential backoff, jitter, retry limits, and circuit breakers |
| Business callbacks | JSON, regex, crypto, or math on EventLoop | Profile by operation and offload boundedly when needed |

TLS, compression, or encoding can legitimately consume CPU. Never strip security features or degrade protocol correctness just to drop CPU before measuring costs, locating bottlenecks, and evaluating safe alternatives.

## 19. Avoid Mitigations That Make Incidents Worse

The following actions usually make systems harder to control:

- **Unboundedly increasing thread counts:** raises context switches and contention without creating more CPU quota.
- **Using unbounded queues:** delays rejections while driving up memory, latency, and deadline expirations.
- **Running CPU tasks with `CallerRunsPolicy` from the EventLoop:** pulls heavy work right back onto the I/O thread.
- **Polling with `while` loops or millisecond schedules:** creates busy-work and burns CPU even with no progress.
- **Retrying immediately on failure:** amplifies dependency outages and adds load.
- **Disabling `AUTO_READ` and forgetting to re-enable it:** Channels can stop reading permanently; manage pause reasons and lifecycle.
- **Re-enabling reads immediately on worker finish:** can bypass outbound queues or global limits that are still exceeded.
- **Only raising write buffer watermarks:** larger buffer thresholds do not make CPU process faster and can raise memory usage.
- **Looking only at average CPU:** misses a single hot EventLoop, elevated p99, or quota throttling.

## 20. Ordered Incident Troubleshooting Workflow

```mermaid
flowchart TD
    A[High CPU or rising latency] --> B[Measure CPU by process and thread]
    B --> C[Collect thread dumps and CPU profile]
    C --> D{Which thread is hot?}
    D -->|EventLoop| E[Find handler, callback, timer, or loop]
    D -->|CPU executor| F[Find hotspot and CPU queue]
    D -->|GC / native / system| G[Analyze allocations, GC, syscalls, or quota]
    E --> H[Fix algorithm, remove blocking, or bounded offload]
    F --> I[Reduce cost, bound concurrency and queues]
    G --> J[Adjust allocation sources or environment after measuring]
    H --> K[Load test and check tail latency]
    I --> K
    J --> K
    K --> L[Set alerts, admission thresholds, and rollback plan]
```

Practical sequence:

1. Confirm start time, load, throughput, latency, CPU quota, and error rate.
2. Determine whether CPU concentrates in EventLoops, executors, GC, native code, or kernel.
3. Use a profiler to find CPU-consuming call stacks; use thread dumps to understand states and call paths.
4. Map stack traces to specific handlers, callbacks, scheduled tasks, and operations.
5. Fix the root cause: bound loops, cut work cost, remove blocking, offload with bounded queues, or apply admission control.
6. Re-verify `ByteBuf` ownership, Channel lifecycle, timeouts, rejections, and backpressure after changing execution threads.
7. Re-run representative load, overload, and slow-dependency scenarios; compare against baseline.
8. Add metrics and alerts to catch queue growth, event loop lag, and CPU throttling early.

## 21. Investigation Example: One EventLoop Slowing Down Many Connections

Suppose a TCP server handles many Channels. Under rising load, a subset of clients report sharply higher p99 latency while total throughput stays nearly flat. `top -H` shows one Netty thread consuming nearly one full core. Two thread dumps seconds apart both show that thread inside the same `decodeAndValidate` method; JFR confirms most CPU is spent in a regular expression evaluating client payloads.

The right conclusion is not immediately "not enough EventLoop threads." Identify which payloads make the regex expensive, bound input length, replace the regex with a predictable-complexity parser, and enforce request deadlines/limits. If validation still demands substantial CPU, move it to a bounded executor with concurrency caps and overload responses when full.

After the change, verify EventLoop lag drops, sibling Channels on the loop stop slowing down, CPU queues do not grow unboundedly, and p99 improves under the same load. Test large valid payloads, malformed payloads, and request bursts to verify input limits hold.

## 22. Investigation Example: Entire Worker Pool Saturated

A service offloads JSON processing to a fixed thread pool. Initially EventLoop lag drops, yet as traffic climbs, worker CPU pins at 100%, queues grow continuously, and requests time out. This indicates offloading protected I/O threads without enforcing admission limits.

Measure CPU time per request, maximum throughput, queue wait time, and p99. Eliminate redundant parsing, bound payloads, size queue capacity against deadlines, cap in-flight requests, and return overload errors when the executor is full. When possible, classify requests by cost so one heavy payload type cannot starve all capacity. Verify client retries use backoff and jitter.

Never enlarge queues just to make rejection charts disappear. Larger queues merely convert early rejections into long latencies, timeouts, and memory growth. A stable system enforces clear limits and explicit behavior when limits are reached.

## 23. Testing with EmbeddedChannel

`EmbeddedChannel` is suited for testing handler logic, input bounds, pause/resume states, and behavior when an executor rejects tasks without opening real sockets. For offloaded code, inject an executor or abstraction so tests can control task execution timing and assert states before and after completion.

Example test skeleton for the rejection branch:

```java
@Test
void rejectsWorkWhenCpuQueueIsFull() {
    CpuExecutor rejectingExecutor = task -> {
        throw new RejectedExecutionException("test queue full");
    };
    EmbeddedChannel channel = new EmbeddedChannel(
        new CpuWorkHandler(rejectingExecutor)
    );

    channel.writeInbound(new Request("small-input"));

    Response response = channel.readOutbound();
    assertEquals(Response.overloaded(), response);
    assertTrue(channel.config().isAutoRead());

    channel.finishAndReleaseAll();
}
```

This is an illustrative example; production code should have `CpuExecutor` as an interface or constructor-injected abstraction so tests can supply fake executors. Also test:

- Task completes successfully and response is written on the right executor.
- Worker throws an exception, Channel closes before callback runs, or executor shuts down.
- Request misses its deadline before the CPU task completes.
- Full queue rejection policy never runs tasks on the EventLoop.
- `AUTO_READ` re-enables only after all pause reasons clear.
- Buffers are copied or properly retained/released across asynchronous work.
- Outbound queue hits high watermark and producer pauses; drops below low watermark and resumes.

`EmbeddedChannel` does not faithfully simulate CPU scheduling, CPU quotas, socket buffers, network congestion, or real multithreaded contention. Use integration and load tests in a production-like environment to verify capacity and latency.

## 24. Load Testing and Acceptance Criteria

Design at least three load profiles: steady load at expected target, short bursts above target, and sustained overload. Add soak tests when needed to catch gradual queue or memory growth. Use realistic payload distributions, including large payloads, malformed inputs, and operations with varying CPU costs.

Monitor simultaneously:

- Throughput and success, rejection, and timeout rates.
- End-to-end p50/p95/p99 latency.
- Process CPU, per-thread CPU, CPU throttling, and context switches.
- EventLoop lag and handler execution durations.
- Active worker counts, queue depth, queue wait time, and rejection counts.
- In-flight request counts, byte queue sizes, and `isWritable()` state.
- Allocation rate, GC CPU/pauses, and direct memory if the pipeline heavily uses `ByteBuf`.

Set pass criteria upfront: p99 meets SLO at target load, queues remain bounded and return to baseline after bursts, overload is shed cleanly, EventLoops are never monopolized by long CPU tasks, reference counting errors do not climb, and memory shows no monotonic growth. Compare results under identical CPU quotas, JVM, Netty, TLS, and input configurations.

## 25. Operations and Alerting

Build dashboards per processing layer: EventLoop, CPU executor, pipeline, outbound, and JVM runtime. Alert on combined trends rather than single static CPU thresholds. For example, alert when high CPU coincides with rising EventLoop lag or sustained CPU queue elevation; alert separately on rising rejections or queues failing to drain after bursts.

Keep metric labels bounded, such as pool name, operation type, or transport. Avoid using channel ID, IP, user ID, or request ID as metric labels because cardinality can grow unboundedly. To investigate individual connections, use sampled traces or logs governed by data protection policies.

Any change to thread counts, queue capacity, `AUTO_READ`, watermarks, or rejection policies needs a baseline, rollback threshold, and post-deploy measurements. Observe after rollout to ensure queues actually shrink, p99 improves, and CPU was not simply shifted from EventLoops to another pool.

## 26. Quick Diagnostic Checklist

- [ ] Determine whether high CPU sits in the process, EventLoop, worker, GC, or kernel.
- [ ] Correlate thread IDs with thread dumps and take multiple samples during the incident.
- [ ] Use JFR or a CPU profiler to pinpoint hot call stacks.
- [ ] Measure EventLoop lag, handler duration, queue depth, and tail latency.
- [ ] Look for blocking calls, non-progressing loops, polling, and backoff-free retries.
- [ ] Inspect payload sizes, decode/encode, regex, compression, TLS, and logging.
- [ ] When offloading, use bounded pools, bounded queues, and intentional rejections.
- [ ] Never let `CallerRunsPolicy` run long CPU tasks on the EventLoop.
- [ ] Coordinate `AUTO_READ`, `channel.isWritable()`, and pause reasons for backpressure.
- [ ] Verify `ByteBuf` ownership, timeouts, Channel close, and executor shutdown.
- [ ] Run steady, burst, and overload tests; compare p99 and recovery behavior.
- [ ] Add dashboards/alerts for EventLoop lag, queues, rejections, and CPU throttling.

## 27. Self-Assessment Exercises

1. One EventLoop thread burns high CPU while other loops stay idle. What evidence would you collect to distinguish one hot Channel from a shared handler bottlenecking multiple Channels?
2. Thread dumps show an EventLoop inside `Future.get()` while thread CPU is low. Why is this still an EventLoop incident and how would you restructure the processing flow?
3. A `while (channel.isWritable())` loop burns CPU even with no data to send. Convert that logic to an event-driven model and explain how to bound the pending queue.
4. A worker pool has 8 threads, an unbounded queue, and constant 100% CPU. Explain why enlarging the queue does not raise throughput, then propose a bounded admission policy.
5. When a CPU task finishes, why should a handler not unconditionally call `setAutoRead(true)`? Describe how to coordinate multiple pause reasons.
6. Profiling shows GC threads consume most of the CPU. Which allocation and GC metrics should be correlated before changing garbage collectors?
7. Design a load test proving that the system rejects early under overload, keeps p99 within SLO at target load, and recovers after bursts.

## 28. References

- Netty 4.1 User Guide: https://netty.io/wiki/user-guide-for-4.x.html
- Netty API, `EventLoop`: https://netty.io/4.1/api/io/netty/channel/EventLoop.html
- Netty API, `EventLoopGroup`: https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html
- Netty API, `ChannelConfig`: https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html
- Netty API, `ChannelOutboundBuffer`: https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html
- Java Flight Recorder documentation: https://docs.oracle.com/en/java/javase/17/jfapi/flight-recorder-api.html
- Java `ThreadPoolExecutor` API: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html

When reading API documentation, check against your project's actual Netty and JDK versions. Examples in this article explain how to organize processing and load control; integrate exception handling, lifecycle management, metrics, and security policies according to your application's protocol.
