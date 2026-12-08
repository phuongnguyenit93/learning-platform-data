# Thread Count, Pending Tasks, and EventLoop Lag in Netty

## 1. Why Observe These Three Signals?

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, learners build asynchronous network clients and servers using `EventLoop`, `Channel`, pipeline handlers, TCP/UDP codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel`. A key advantage of Netty is that a small number of I/O threads can serve a massive number of Channels. However, that model requires EventLoop callbacks to finish quickly, avoid blocking I/O, and keep scheduled task queues under control.

Suppose a WebSocket server holds 20,000 connections across four worker EventLoops. One handler runs a blocking JDBC call taking 400 ms inside `channelRead0()`. Even if the JVM has plenty of idle CPU capacity, that EventLoop cannot return to serve other Channels on the same thread while blocked on JDBC. Clients may experience delayed Ping/Pong, read timeouts, slow responses, and reconnect storms. Looking only at average CPU or requests/sec makes the issue hard to diagnose.

Three metric groups answer three questions:

1. **Thread count:** How many threads exist, what role does each serve, and are counts growing abnormally or being held too long?
2. **Pending tasks:** How much enqueued work is waiting in an EventLoop or business executor? Which queue is growing?
3. **EventLoop scheduling lag:** If a callback was scheduled for time T, how late did it actually start?

**No single metric suffices on its own.** An EventLoop blocked inside one long callback may show very few pending tasks; broker queues not yet submitted to Netty do not show up in `pendingTasks()`; low lag alongside a slow database still degrades request p99.

After this lesson, you will be able to distinguish I/O threads from business threads; measure, interpret, and export queue/lag metrics; configure bounded executors; relate EventLoop lag to GC, CPU, TLS, and backpressure; and write tests, dashboards, and incident playbooks.

## 2. Diagram of Thread Types in a Netty Server

```mermaid
flowchart TB
    C["Many TCP/WebSocket clients"] --> B["Boss EventLoopGroup<br/>accept connections"]
    B --> W["Worker EventLoopGroup<br/>I/O and pipeline"]
    W --> H["Nonblocking handler"]
    H -->|"Blocking / long CPU task"| E["Bounded business executor"]
    E -->|"Completion"| W
    H -->|"Async I/O"| D["Async DB/HTTP/broker"]
    D -->|"Result"| W
```

| Thread Group | Role | Primary Observability Metrics |
| --- | --- | --- |
| Boss EventLoop | Accept new connections, register accepted Channels | Executor count, pending tasks, lag, accept/connect rate |
| Worker EventLoop | Socket read/write, codecs, pipeline callbacks, timers | Per-loop lag, pending tasks, Channel count, throughput |
| Business worker pool | Blocking SDKs, CPU tasks, or work offloaded from EventLoop | Active threads, queue depth/wait, rejections, execution time |
| Async client/executor | Dependency I/O and callbacks | In-flight requests, connection-pool wait, timeouts |
| JVM/internal threads | GC, JIT, loggers, telemetry exporters, schedulers | JVM threads, GC pauses, CPU, thread growth |

Example of explicit thread-count configuration:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

NioEventLoopGroup boss = new NioEventLoopGroup(1);
NioEventLoopGroup workers = new NioEventLoopGroup(4);

ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class);

// Still requires childHandler(...), option(...), and bind(...).
// Shut down both groups with shutdownGracefully().
```

Configuring one boss and four workers **does not mean the JVM only has five threads**. Pools may spawn threads on demand; the JVM runs GC/JIT threads; the application may create worker pools, HTTP clients, and async loggers. Default EventLoop thread counts depend on Netty version and runtime settings; do not assume "always equals CPU count."

**An EventLoop is not one thread per Channel.** One worker serves many Channels. On the standard inbound path, callbacks for a given Channel execute sequentially on its assigned EventLoop. If a callback blocks, every Channel sharing that loop stalls, even clients not calling the slow dependency.

### 2.1. Choosing Thread Counts Based on Workload

Factors to consider include actual container CPU allocation, TLS/codec/JSON cost, active connection count, byte/message frequency, task offload ratio, scheduling overhead, and replica count. Increasing workers from 4 to 32 will not fix a blocking JDBC query in a handler; it can even increase concurrent load against an already overloaded dependency. Tuning decisions require load testing and telemetry.

## 3. Commonly Confused Wait Times

| Metric | From Where to Where? | Explanation |
| --- | --- | --- |
| **EventLoop scheduling lag** | Scheduled task deadline → callback actually starts | The loop could not run on time |
| **Executor queue wait** | Task submitted → worker starts executing | Backlog in the business pool |
| **Task execution duration** | Task starts → task finishes | CPU or blocking time of the work |
| **Business latency** | Request received → processing/response completes | End-to-end business SLO |
| **Downstream latency** | API/DB call starts → completion | Whether a dependency is slow |
| **Outbound write latency** | Write called → Netty write future completes | Pipeline/socket pressure |
| **Client ACK latency** | Server sends data → client confirms processing | Peer business consumption rate |

For example, 2 ms EventLoop lag with 5-second request p99 points to database or connection-pool waits. Conversely, 600 ms EventLoop lag despite healthy average business response times indicates a group of Channels is at risk of heartbeat timeouts. A successful write `ChannelFuture` does not prove the peer application processed the bytes; if business confirmation is required, implement an app-level ACK.

## 4. Observing Thread Counts: JVM, Netty, and Business Executors

The JVM exposes `ThreadMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
int liveThreads = bean.getThreadCount();
int daemonThreads = bean.getDaemonThreadCount();
int peakThreads = bean.getPeakThreadCount();
long totalStarted = bean.getTotalStartedThreadCount();

// Record proper gauges/counters; never log per request in the EventLoop.
```

**How to interpret:**

- `getThreadCount()` is total live JVM threads, not Netty worker count.
- `getPeakThreadCount()` helps spot past thread spikes, but does not show how many threads are currently busy.
- `getTotalStartedThreadCount()` can climb even when live thread count stays flat, revealing thread churn/creation-destruction.
- Live threads are not necessarily consuming CPU; they may be idle, blocked, waiting, or running.

During investigations, correlate thread dumps, profilers, per-thread CPU time (if supported), GC pauses, CPU throttling, and per-executor metrics. Never take continuous thread dumps inside the EventLoop; collect them under controlled operational tooling.

### 4.1. Channel Count Does Not Determine Thread Count

```text
20,000 TCP/WSS Channels
        |
        v
4 EventLoop workers
        |
        +---- worker-0: Channel A, D, G, ...
        +---- worker-1: Channel B, E, H, ...
        +---- worker-2: Channel C, F, I, ...
        +---- worker-3: ...
```

Distributing Channels evenly by **count** does not guarantee equal **processing load**. One Channel emitting 10,000 messages/sec can be heavier than thousands of idle Channels. Thus you need both throughput/CPU by handler type and per-EventLoop lag.

## 5. What Pending Tasks Are—and Are Not

An EventLoop interleaves I/O with tasks from `execute(...)` and callbacks/timers from `schedule(...)`:

```java
channel.eventLoop().execute(() -> refreshSessionState());

channel.eventLoop().schedule(
        () -> checkHeartbeat(),
        5, java.util.concurrent.TimeUnit.SECONDS);
```

For EventLoops extending `SingleThreadEventExecutor`, Netty 4.1 exposes `pendingTasks()`. You can sample a snapshot across a worker group:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.SingleThreadEventExecutor;

public final class QueueSampler {
    private QueueSampler() {}

    public static void sample(EventLoopGroup group) {
        int index = 0;
        for (EventExecutor executor : group) {
            if (executor instanceof SingleThreadEventExecutor) {
                int pending =
                    ((SingleThreadEventExecutor) executor).pendingTasks();
                // Demo: in production export as a gauge with a stable loop ID.
                System.out.println("loop-" + index + ": " + pending);
            }
            index++;
        }
    }
}
```

`System.out.println` here is strictly for CLI/testing; never log continuously on the EventLoop. Exporters should sample lightly at moderate intervals without creating a separate label per Channel.

**Limitations of this metric:**

1. It is not the count of unanswered requests or active Channels.
2. It does not necessarily include all future scheduled tasks; queue internals depend on the implementation.
3. It does not measure bytes sitting in kernel sockets, Netty outbound buffers, TLS, or application queues.
4. It does not count a currently executing task as pending; a handler stuck for 500 ms can show nearly 0 pending tasks yet high lag.
5. It is a snapshot mutated concurrently by producers and consumers; never assert exact equalities under heavy load.

Accessing `Channel.unsafe()` to inspect internal structures for metrics is an anti-pattern. Rely on public APIs and application-managed metrics.

### 5.1. Other Queues Requiring Separate Monitoring

```mermaid
flowchart LR
    A["Broker / requests"] --> Q["App mailbox / in-flight"]
    Q --> L["EventLoop task queue"]
    L --> H["Handler / codec"]
    H --> P["Business worker queue"]
    P --> D["Database / API"]
    H --> O["Netty outbound / TLS"]
    O --> S["Socket send buffer"]
```

If an external worker continuously enqueues millions of tasks via `channel.eventLoop().execute(...)`, the EventLoop task queue can grow before the handler runs to check quotas. Bounded mailboxes, demand/credit, or admission **before the schedule point** are the proper safeguards. `channel.isWritable()` reflects outbound pressure, not pending EventLoop tasks.

## 6. Measuring EventLoop Scheduling Lag

Schedule a lightweight callback expected to run after a fixed interval. When the callback starts, measure how much actual time exceeded the deadline:

```text
scheduledAt = System.nanoTime()
dueAt       = scheduledAt + intervalNanos

When the callback runs:
actualAt    = System.nanoTime()
lagNanos    = max(0, actualAt - dueAt)
```

For example, if a task is due at T+100 ms and runs at T+260 ms, observed lag is roughly 160 ms. The measurement reflects blocking handlers, CPU-heavy code, GC pauses, CPU throttling, task queues, and timer resolution. It **does not isolate the root cause by itself**; correlate with CPU, GC, and handler durations.

Use `System.nanoTime()` for durations, never `System.currentTimeMillis()`, because wall clocks can jump. Convert nanoseconds consistently to seconds/milliseconds on export. Never create a lag timer **per Channel**: one lightweight probe **per EventLoop** is appropriate.

### 6.1. Measure Both Per-Loop and Group-Wide

If three EventLoops have 2 ms lag while one EventLoop has 500 ms lag, a group-wide average hides the affected Channels. Track both the group-wide lag distribution and a hot-loop indicator such as recent max lag or per-loop gauge. Loop labels must use a small, fixed ID set such as `worker-0`, `worker-1`, never request IDs or Channel IDs.

## 7. Code: Nonblocking Asynchronous Lag Probe

The class below owns one timer per EventLoop. It schedules the next measurement only after handling the previous sample, avoiding a burst of "catch-up" tasks after a long pause. The metric callback must be **extremely lightweight**, with no HTTP calls, file writes, or synchronous logging.

```java
import io.netty.channel.EventLoop;

import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.LongConsumer;

public final class EventLoopLagProbe {
    private final EventLoop loop;
    private final long periodNanos;
    private final LongConsumer metric;

    // Mutate this state only on the EventLoop itself.
    private boolean running;
    private ScheduledFuture<?> scheduled;

    public EventLoopLagProbe(
            EventLoop loop, long periodMillis, LongConsumer metric) {
        if (periodMillis <= 0) {
            throw new IllegalArgumentException("periodMillis must be > 0");
        }
        this.loop = Objects.requireNonNull(loop);
        this.metric = Objects.requireNonNull(metric);
        this.periodNanos = TimeUnit.MILLISECONDS.toNanos(periodMillis);
    }

    public void start() {
        onLoop(() -> {
            if (running) return;
            running = true;
            scheduleNext();
        });
    }

    public void stop() {
        onLoop(() -> {
            running = false;
            if (scheduled != null) {
                scheduled.cancel(false);
                scheduled = null;
            }
        });
    }

    private void scheduleNext() {
        if (!running) return;
        long dueAt = System.nanoTime() + periodNanos;

        try {
            scheduled = loop.schedule(() -> {
                if (!running) return;
                long actualAt = System.nanoTime();
                long lag = lagNanos(dueAt, actualAt);

                try {
                    metric.accept(lag);
                } catch (RuntimeException instrumentationFailure) {
                    // Never let metric failures stop the EventLoop.
                    // Track exporter/metric failures in a separate subsystem.
                } finally {
                    if (running) scheduleNext();
                }
            }, periodNanos, TimeUnit.NANOSECONDS);
        } catch (RejectedExecutionException shuttingDown) {
            running = false;
            scheduled = null;
        }
    }

    static long lagNanos(long dueAt, long actualAt) {
        return Math.max(0L, actualAt - dueAt);
    }

    private void onLoop(Runnable action) {
        if (loop.inEventLoop()) {
            action.run();
        } else {
            try {
                loop.execute(action);
            } catch (RejectedExecutionException shuttingDown) {
                // Group is shutting down; do not schedule a new timer.
            }
        }
    }
}
```

**Probe limitations:**

1. It measures **scheduling lag of the probe itself**, not individual handler duration or request p99.
2. If an EventLoop blocks once for 700 ms, the delayed probe callback records one high lag sample; it does not produce separate samples for every missed 100 ms tick.
3. Accuracy depends on OS, JVM, and container scheduler/timer resolution. Calibrate against a real baseline.
4. Calling a slow metric exporter synchronously from the probe makes measurement itself slow down the EventLoop; keep exporters decoupled.
5. On shutdown, stop probes before shutting down the group. Missing samples over a period may indicate an exporter/scrape failure rather than zero lag.

### 7.1. Attaching One Probe per Worker EventLoop

```java
import io.netty.channel.EventLoop;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.util.concurrent.EventExecutor;

import java.util.ArrayList;
import java.util.List;

NioEventLoopGroup workers = new NioEventLoopGroup(4);
List<EventLoopLagProbe> probes = new ArrayList<>();

int index = 0;
for (EventExecutor executor : workers) {
    EventLoop loop = (EventLoop) executor;
    final String loopId = "worker-" + index++;

    EventLoopLagProbe probe = new EventLoopLagProbe(
            loop, 100, nanos -> {
                // Application-provided function recording into a pre-created histogram.
                recordLagMetric(loopId, nanos);
            });

    probes.add(probe);
    probe.start();
}

// On shutdown:
// for (EventLoopLagProbe probe : probes) probe.stop();
// workers.shutdownGracefully();
```

`recordLagMetric` is an illustrative function defined by the application's observability adapter, such as Micrometer/OpenTelemetry histograms or an in-memory recorder. Never register new meters on every tick; keep labels bounded.

### 7.2. How to Choose the Sampling Period?

One probe every 100 ms per loop produces roughly 10 samples/sec/loop when healthy. Too sparse a period can miss brief spikes; too frequent a period adds scheduling and metric overhead. Starting at 100–500 ms is an **illustrative baseline**, then evaluate actual overhead and SLO requirements. Systems with tight deadlines may choose another interval after measuring timer resolution and instrumentation cost.

## 8. Observing Worker Pools: Active Threads, Queues, and Wait Time

When offloading blocking JDBC or heavy computation, business queues must be bounded independently of Netty's EventLoop. Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());

// Max 8 worker threads; 64 queued tasks.
// AbortPolicy rejects rather than blocking the EventLoop when the pool is full.
```

Metrics exposed by `ThreadPoolExecutor`:

```java
int threads = businessPool.getPoolSize();
int active = businessPool.getActiveCount();
int queued = businessPool.getQueue().size();
long completed = businessPool.getCompletedTaskCount();
long scheduled = businessPool.getTaskCount();

// Approximate snapshots since the executor is updated concurrently.
```

| Metric | Meaning | Limitation |
| --- | --- | --- |
| `getPoolSize()` | Current thread count | Not the count of busy threads |
| `getActiveCount()` | Approximate threads running tasks | Point-in-time snapshot |
| `getQueue().size()` | Tasks waiting for a worker | Excludes tasks already running |
| `getCompletedTaskCount()` | Total completed tasks | Insufficient to tell latency |
| `getTaskCount()` | Approximate accepted/scheduled tasks | Does not replace request/rejection counters |

**Also measure queue wait and execution time**, because 20 queued tasks is harmless at 1 ms per task, yet severe if each task waits 5 seconds.

### 8.1. Wrapper Measuring Queue Wait with a Monotonic Clock

```java
import java.util.Objects;
import java.util.concurrent.Executor;

public final class TimedExecutor implements Executor {
    public interface Metrics {
        void queueWaitNanos(long elapsed);
        void executeNanos(long elapsed);
    }

    private final Executor delegate;
    private final Metrics metrics;

    public TimedExecutor(Executor delegate, Metrics metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public void execute(Runnable work) {
        long acceptedAt = System.nanoTime();
        delegate.execute(() -> {
            long startedAt = System.nanoTime();
            try {
                metrics.queueWaitNanos(
                        Math.max(0, startedAt - acceptedAt));
                work.run();
            } finally {
                long finishedAt = System.nanoTime();
                metrics.executeNanos(
                        Math.max(0, finishedAt - startedAt));
            }
        });
    }
}
```

This illustrates measurement; real applications must ensure metric callbacks neither throw exceptions that alter task outcomes nor block. If `delegate.execute()` rejects before accepting a task, count **rejected tasks** separately at the caller; that task has no execution duration.

### 8.2. Why Bounded Queues and Rejections Are Healthy Signals

When an 8-worker + 64-queue pool fills up, safe behavior is controlled rejection, backpressure, or returning a protocol `BUSY` response. Unbounded queues can accumulate millions of tasks holding heap/`ByteBuf` memory and trigger OOM before clear warnings appear. Using `CallerRunsPolicy` from an I/O EventLoop executes blocking work directly on the EventLoop, spiking lag.

**Never blindly raise queue size to 100,000** to silence rejection metrics. That merely converts overload errors into extreme latency and memory pressure. Fix the downstream root cause, rate limits, per-client/global quotas, and deadlines.

## 9. Combining the Three Signals to Diagnose Issues

| Observation | Hypothesis to Verify |
| --- | --- |
| High lag, pending tasks climbing steadily | Tasks enqueued faster than EventLoop drains them, or long callbacks |
| High lag, pending tasks near 0 | One long callback, blocking I/O, GC pause, or CPU throttling |
| Low lag, business pool queue growing | Backend or worker pool bottleneck; I/O remains responsive |
| Pool active near max, queue growing, rejections up | Pool saturated; shed load/investigate dependencies |
| JVM thread count rising at steady load | Repeated pool creation, thread leak, faulty shutdown lifecycle |
| Many unwritable Channels yet low lag | Outbound/backpressure or slow receivers, not necessarily EventLoop congestion |
| All loops lag simultaneously | Stop-the-world GC, CPU throttling, contention, or synchronized task storm |
| One worker very high lag, others fine | Hot Channel, CPU-heavy handler, or localized blocking callback |
| Business p99 high while lag and queues fine | Remote API, DB locks, client ACK, or network latency |

Example 1:

```text
10:00:00  Database starts slowing down.
10:00:03  Business pool active = 8/8, queue = 60/64.
10:00:04  Pool rejections climb.
10:00:05  Business p99 climbs from 200 ms to 5 s.
10:00:06  EventLoop lag remains under 5 ms.
```

Likely cause: backend/business pool saturation rather than too few I/O threads. Inspect DB latency, connection pool wait, retries, and admission policy.

Example 2:

```text
11:00:00  Handler deployed that decompresses large payloads on the EventLoop.
11:00:02  worker-2 records 850 ms lag; other workers ~3 ms.
11:00:03  Channels on worker-2 experience Ping/Pong timeouts.
11:00:04  Reconnects climb, potentially amplifying load further.
```

Likely cause: heavy/unbounded work on worker-2. Run a CPU profiler, time handlers, and enforce frame/decompression limits instead of simply adding EventLoops.

## 10. Should a Metric Be a Gauge, Counter, or Histogram?

| Suggested Name | Type | Recommended Labels | Meaning |
| --- | --- | --- | --- |
| `jvm_threads_live` | Gauge | instance | Current live JVM thread count |
| `netty_eventloop_pending_tasks` | Gauge | role, fixed loop ID | Pending tasks per EventLoop |
| `netty_eventloop_lag_seconds` | Histogram | role, optional loop ID | Scheduling lag distribution |
| `netty_eventloop_lag_threshold_total` | Counter | role, threshold class | Ticks exceeding threshold |
| `business_executor_active_threads` | Gauge | pool | Threads executing tasks |
| `business_executor_queue_depth` | Gauge | pool | Queued tasks |
| `business_executor_rejected_total` | Counter | pool, reason | Rejected tasks |
| `business_executor_queue_wait_seconds` | Histogram | pool, task class | Worker queue wait duration |
| `business_executor_duration_seconds` | Histogram | pool, task class | Task execution duration |
| `netty_channels_active` | Gauge | listener | Active Channel count |
| `netty_channels_unwritable` | Gauge | listener | Outbound pressure |
| `netty_write_completion_seconds` | Histogram | message class | Write completion latency |
| `jvm_gc_pause_seconds` | Runtime metric | cause | JVM pause duration |
| `container_cpu_throttled_total` | Source-dependent Counter | instance | CPU throttling time/events |

These names are **design suggestions**, not built-in Netty metrics. Wire Netty and JVM public APIs into Micrometer/OpenTelemetry or your application metric system. Never attach request ID, Channel ID, or user ID as a label on every sample: cardinality will explode.

### 10.1. Micrometer Example

If the application already uses Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

Timer lagTimer = Timer.builder("netty.eventloop.lag")
        .description("Delay of scheduled EventLoop probe")
        .tag("role", "worker")
        .publishPercentileHistogram()
        .register(registry);

EventLoopLagProbe probe = new EventLoopLagProbe(
        loop, 100,
        nanos -> lagTimer.record(nanos, TimeUnit.NANOSECONDS));

probe.start();
```

`registry` and `loop` are provided by the application, with Micrometer dependencies present. Register the recorder **once**, then record samples in-memory; never construct a new histogram per tick. How p95/p99 and exported units are computed depends on the registry/backend and meter configuration.

### 10.2. Do Not Let Telemetry Become the Source of Lag

```java
// Anti-pattern: NEVER run code like this inside an EventLoop callback.
String json = expensiveSerializeForLog(message);
remoteHttpMetricsClient.sendSynchronously(json);
Thread.sleep(10);
```

Synchronous logs, HTTP exporters, or generating large stack traces at high rates cause EventLoop lag. Exporters must run asynchronously on dedicated threads with bounded queues; monitoring also needs sampling/rate limits during error bursts.

## 11. Relationship to Channel, TLS, and Backpressure

An EventLoop can have low lag while clients still read responses very slowly. `Channel.isWritable()` indicates writability tied to outbound pending bytes and related flags, **not** pending EventLoop tasks.

```text
EventLoop pendingTasks = 0
Channel isWritable()   = false
```

This happens when the TCP send buffer cannot drain fast enough. Conversely:

```text
EventLoop pendingTasks = 1000
Channel isWritable()   = true
```

Application callbacks may be queueing up while the transport is not yet congested. Therefore, correlate `channelWritabilityChanged()`, `WriteBufferWaterMark`, outbound queued bytes, write future latency, and event-loop lag.

TLS also has its own CPU, buffer, and deadline demands: handshakes, TLS record encryption, and `close_notify` shutdowns add load. When handshake timeouts spike together, inspect TLS CPU, EventLoop lag, auth latency, and connection storms before merely raising timeouts. With HTTP/2, stream flow-control can throttle data even while the underlying TCP Channel remains writable.

## 12. Common Causes of Rising EventLoop Lag

### 12.1. Blocking I/O in a Pipeline Handler

```java
// WRONG: running a synchronous database SDK on the I/O EventLoop.
@Override
protected void channelRead0(ChannelHandlerContext ctx, Request request) {
    Result result = jdbcClient.query(request); // May block for a long time.
    ctx.writeAndFlush(result);
}
```

A blocking handler stalls every Channel sharing that EventLoop. Replace it with an async client using callbacks or offload to a bounded executor—never call `Future.get()`/`sync()` to wait for a worker on the EventLoop. If a dependency is slow, downstream and worker-queue metrics should reflect it while EventLoop lag stays low when properly offloaded.

### 12.2. CPU-Heavy Decoders/Handlers

Deep JSON nesting, regexes with catastrophic backtracking, large payload decompression, TLS encryption, cryptographic operations, or huge batch loops can monopolize a single callback. Bound frame/size/nesting limits, process work in bounded batches, and offload heavy CPU tasks appropriately; use a CPU profiler and handler timing to locate hotspots.

### 12.3. Timer and Scheduled Task Storms

If 50,000 Channels all schedule heartbeats every 30 seconds in lockstep, the server can hit synchronized callback spikes. Use jitter, stagger schedules, coalesce periodic work where appropriate, and schedule only needed tasks. Never create a per-Channel lag timer; one lightweight probe per EventLoop suffices to monitor scheduling health.

### 12.4. Synchronous Logging or Exporters

Repeatedly logging stack traces, making blocking remote HTTP logging calls, formatting huge JSON payloads on the EventLoop, or scanning the heap during error floods introduces lag. Use asynchronous loggers with bounded queues, sampling, and rate limiting; measure observability overhead during load tests.

### 12.5. GC, CPU Throttling, and Memory Pressure

GC pauses stall all EventLoops simultaneously. Under container CPU throttling, timers fire late even when threads make no blocking calls. Track GC duration/count, CPU utilization, throttled time, allocation rate, direct-memory pressure, and runnable thread counts. Never blame every lag spike on a handler bug.

### 12.6. Fan-Out and Outbound Saturation

Broadcasting to thousands of Channels via per-message `writeAndFlush()` triggers heavy callback, codec, and write overhead. Batch appropriately, check `isWritable()`, bound queues, and yield the EventLoop between turns. When peers stop reading, watermarks only signal pressure—they **do not stop** an application from writing unboundedly.

## 13. Measuring Handler Duration Without Skewing Results

Beyond scheduling lag, you can add a handler that times synchronous execution of downstream handlers in the pipeline.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.function.LongConsumer;

public final class InboundTimingHandler
        extends ChannelInboundHandlerAdapter {

    private final LongConsumer recorder;

    public InboundTimingHandler(LongConsumer recorder) {
        this.recorder = recorder;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        long start = System.nanoTime();
        try {
            ctx.fireChannelRead(msg);
        } finally {
            long elapsed = Math.max(0L, System.nanoTime() - start);
            recorder.accept(elapsed); // Fast metric recording only, nonblocking.
        }
    }
}
```

**Limitation:** this times **synchronous** event propagation through subsequent handlers executed on that call stack. If a downstream handler dispatches to another executor or initiates an async request and returns, it **does not** measure full business duration. For end-to-end request duration, track timestamps/correlation IDs from request admission to contract completion. If the recorder can throw, guard instrumentation errors in production so metric failures never turn valid events into failures.

### 13.1. Offloading Properly and Measuring Queue Wait

Abbreviated example of a handler accepting `ByteBuf` input:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.ReferenceCountUtil;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class OffloadedMessageHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor boundedWorkerPool;

    public OffloadedMessageHandler(Executor boundedWorkerPool) {
        this.boundedWorkerPool = boundedWorkerPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        if (inbound.readableBytes() > 4096) {
            ctx.close();
            return;
        }

        // Independent snapshot; SimpleChannelInboundHandler will release inbound.
        byte[] copy = new byte[inbound.readableBytes()];
        inbound.getBytes(inbound.readerIndex(), copy);

        try {
            boundedWorkerPool.execute(() -> {
                // Blocking/CPU business processing on worker, not EventLoop.
                byte[] response = processBusiness(copy);
                try {
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive() &&
                                ctx.channel().isWritable()) {
                            ctx.writeAndFlush(
                                    io.netty.buffer.Unpooled.wrappedBuffer(response));
                        } else {
                            ctx.close();
                        }
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // EventLoop stopped accepting tasks; drop unwritten response.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            ctx.close();
        }
    }

    private static byte[] processBusiness(byte[] request) {
        // Business placeholder; production needs error/deadline policies.
        return request;
    }
}
```

This illustrates thread boundaries, **not a complete production handler**: production code still needs worker error handling, cancellation, response ordering, per-channel/global quotas, and bounds on completion tasks queued back to the EventLoop. `Executor` only guarantees a bounded queue if the underlying implementation is configured with one; never pair an unbounded queue and call offloading safe. If workers produce large responses, enforce response size/budgets and backpressure. The handler omits `release()` on inbound because `SimpleChannelInboundHandler` auto-releases by default; the response `ByteBuf` transfers ownership to the outbound pipeline on write.

## 14. Dashboards: From JVM to Client Experience

An effective dashboard typically organizes four panel groups:

### 14.1. EventLoop and Channel

- Lag p50, p95, p99 across boss/workers.
- Recent max lag, pending tasks per loop.
- Active Channels, unwritable Channels, and unwritable duration.
- Inbound/outbound bytes and messages, connection and handshake rates.

### 14.2. Worker Pool and Downstream

- Pool size, active threads, queue depth, queue utilization.
- Queue wait p95/p99, task execution p95/p99.
- Rejected tasks/s, backend timeouts, DB/HTTP connection-pool wait.
- In-flight requests, saturation per dependency.

### 14.3. JVM and Infrastructure

- Live/peak threads, CPU, CPU throttling.
- Heap/direct memory, pooled allocator stats, allocation rate.
- GC pauses, file descriptors, and socket counts.
- Event loop probe sample count/liveness, exporter errors.

### 14.4. End-to-End Business

- Request p50/p95/p99 and error rate.
- TLS handshake p95/p99, authentication latency.
- Outbound write completion and application ACK latency.
- Reconnect attempts, sessions truly reaching READY.

Align all timelines on **the same time axis** so causal order stands out: e.g., worker queue climbing before business p99, or CPU throttling rising right before synchronized lag spikes.

### 14.5. Example Dashboard Interpretation

| Time | Worker active | Worker queue | EventLoop lag p99 | Business p99 |
| --- | ---: | ---: | ---: | ---: |
| 09:00 | 2/8 | 0 | 3 ms | 150 ms |
| 09:05 | 8/8 | 60/64 | 4 ms | 2,500 ms |
| 09:06 | 8/8 | 64/64 | 5 ms | 5,000 ms |
| 09:10 | 3/8 | 3/64 | 3 ms | 250 ms |

This simulated data suggests backend/worker pool saturation while EventLoops continue scheduling on time. Adding I/O threads is not the priority fix; inspect dependencies, queue wait, retries, and admission.

## 15. Setting Alerts and SLOs Without False Pages

**Illustrative** thresholds, to be calibrated against your baseline and SLOs:

| Condition | Suggested Action |
| --- | --- |
| Worker EventLoop lag p99 > 25 ms for 5 consecutive minutes | Check GC, CPU, and blocking callbacks |
| Max lag > 200 ms repeatedly within one minute | Hunt for hot loops, pauses, or timer storms |
| Pending tasks climbing steadily for 5 minutes | Check task producers and processing capacity |
| Business queue > 80% capacity for 3 minutes | Inspect backend latency and worker pool saturation |
| Rejections rising alongside bad business p99 | Enforce overload policy, investigate downstream |
| Live threads climbing under steady load | Check for thread leaks / pool lifecycle bugs |
| Many unwritable Channels and memory pressure | Throttle producers, bound queues, handle slow receivers |

Do not page rigidly on **a single elevated lag tick** if business requirements tolerate minor jitter; GC or OS scheduling can create brief spikes. Real-time systems with tight deadlines require stricter thresholds. Prefer percentiles, threshold-exceedance ratios, sustained windows, and service error rates.

**Sampling bias:** A 100 ms probe cannot catch every short blocking call falling between ticks. Probe p99 **is not** the p99 of all callbacks. To identify slow handlers, measure execution durations/traces and run profilers when needed.

## 16. Testing from Math to Real Netty

### 16.1. Unit Testing the Lag Formula

`lagNanos()` in `EventLoopLagProbe` can be tested deterministically:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EventLoopLagProbeTest {
    @Test
    void lagIsNonNegativeAndUsesMonotonicDeadline() {
        assertEquals(0L, EventLoopLagProbe.lagNanos(1_000, 900));
        assertEquals(0L, EventLoopLagProbe.lagNanos(1_000, 1_000));
        assertEquals(300L, EventLoopLagProbe.lagNanos(1_000, 1_300));
    }
}
```

This tests only the arithmetic; it does not prove real Netty timers achieve nanosecond precision. For timing tests, abstract the clock and scheduler to inject fake time.

### 16.2. Testing Task Scheduling with EmbeddedChannel

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ScheduledHandlerTest {
    @Test
    void queuedCallbackRunsWhenPendingTasksAreDrained() {
        AtomicInteger counter = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
                new ChannelInboundHandlerAdapter() {
                    @Override
                    public void channelRead(ChannelHandlerContext ctx,
                                            Object msg) {
                        ctx.executor().execute(counter::incrementAndGet);
                        ReferenceCountUtil.release(msg);
                    }
                });

        channel.writeInbound("hello");
        channel.runPendingTasks();
        assertEquals(1, counter.get());
        channel.finishAndReleaseAll();
    }
}
```

`EmbeddedChannel` validates callback ordering, scheduled tasks, and handler cleanup, but **does not** simulate network throughput, kernel selectors, TCP congestion, or real CPU throttling/GC. Real EventLoop lag measurements require integration/load tests using `NioEventLoopGroup`.

### 16.3. Observability Test Matrix

| Scenario | Test Action | Expected Metrics |
| --- | --- | --- |
| Thousands of idle Channels | Ramp connections without traffic | Thread count relatively stable; lag low |
| Valid inbound burst | Send many messages simultaneously | Pending tasks/lag may spike then recover |
| Slow downstream | Bounded worker pool has queued tasks | Worker active/queue wait climb; EventLoop lag stays low if offloaded properly |
| CPU-heavy handler | Apply bounded CPU load | Lag rises on the executing loop; handler duration rises |
| GC pause during test | Apply controlled allocation pressure | GC duration and lag rise together |
| Very slow client reader | Pause client socket reads | Unwritable/write latency rise; lag may remain low |
| Worker pool full | Submit beyond threads + queue capacity | Rejections rise; queue stays capped |
| Reconnect storm | Many clients reconnect after outage | Accept/TLS lag and retry/reconnect metrics rise |
| Shutdown | Close Channels and EventLoopGroup | Probes stop; timers and thread lifecycles clean |

Never put `Thread.sleep()` inside a production I/O handler to "simulate" slow networks. In isolated tests, generate controlled workloads or simulate slow backends on the worker pool, then compare telemetry against baseline. Always enforce test timeouts and cleanup so test processes never hang.

### 16.4. Measuring Instrumentation Overhead

Run identical workloads with and without lag probes and logging/metrics enabled; compare CPU, throughput, business p99, GC, and memory. For example, 100 EventLoops × 1 ms probes generate heavy sample and histogram update volume. A 100–500 ms interval is only a starting point, not guaranteed optimal for all services.

## 17. Investigation Playbook When Lag Rises

1. **Confirm scope:** one loop, one node, or whole cluster? Boss or worker? Does it coincide with a deploy, traffic spike, or GC?
2. **Check the right executor queues:** is EventLoop pending rising or business pool queue rising? Are there app/broker queues outside Netty?
3. **Check CPU/GC/throttling:** are pauses occurring or runnable threads contending for CPU?
4. **Take controlled thread dumps/profiles:** are EventLoop stacks in parsers, JDBC, blocking HTTP calls, synchronized locks, disk/log I/O, or fan-out loops?
5. **Correlate Channel traffic:** hot tenants, hot Channels, huge messages, heavy TLS handshakes, or synchronized Ping timers?
6. **Check downstream:** did DB/API latency and connection-pool wait climb before lag?
7. **Check outbound:** `isWritable()`, queued bytes, write latency, and slow receivers.
8. **Relieve pressure at the right layer:** offload blocking work, limit concurrency, bound queues, reduce batches, fix parsers, isolate pools, or scale infrastructure.
9. **Verify after fixing:** compare lag, pending, rejections, business p99, GC, CPU, and error rates against baseline.

Increasing EventLoop thread count **should not be your first reflex**. If the root cause is a blocking API, adding threads masks symptoms while pushing even more concurrent calls onto a slow backend. If the root cause is container CPU throttling, adding threads worsens CPU contention.

## 18. Practice Exercises

**Exercise 1 — Thread counts.** A server configures `NioEventLoopGroup(1)` for boss, `NioEventLoopGroup(8)` for workers, and a 12-thread business pool. Why might `ThreadMXBean.getThreadCount()` not equal 21? Why don't 50,000 Channels require 50,000 threads?

**Exercise 2 — Diagnosing a hot loop.** For 10 minutes, worker-3 shows lag p99 = 400 ms while pending tasks stay at 0–3; other workers stay under 5 ms. Propose four hypotheses and how to test each.

**Exercise 3 — Executor queue.** Create a `ThreadPoolExecutor` with 4 threads, queue capacity 16, and `AbortPolicy`. Measure active threads, queue depth, queue wait, and rejections under 100 requests. Explain the danger of `CallerRunsPolicy`.

**Exercise 4 — Lag probe.** Add a counter for ticks exceeding 50 ms lag and a last-lag gauge to `EventLoopLagProbe`, without creating new meters per tick. Write a unit test with a fake clock to verify deadlines and `stop()`.

**Exercise 5 — Slow receiver.** EventLoop pending tasks = 0 yet a Channel has `isWritable() == false`. Explain this state and which metrics/bounded queues are needed to protect memory.

**Exercise 6 — Upstream task flood.** A broker pushes 100,000 callbacks/sec via `eventLoop.execute(...)`, while the handler processes 100/sec. Where must admission control live so the EventLoop task queue does not grow unboundedly?

**Exercise 7 — Dashboard.** Design a dashboard covering thread counts, pending tasks, EventLoop lag, worker queues, GC, CPU throttling, TLS handshakes, unwritable Channels, and business p99. Explain an incident using **at least two time-correlated metrics**.

### Answer Hints

- Exercise 1: JVM runs GC/JIT/loggers/other pools; threads may start lazily; one EventLoop multiplexes many Channels.
- Exercise 2: blocking callback, CPU-heavy parser, OS thread scheduling, lock contention, or GC; inspect profiler, thread dumps, GC, and per-loop traffic.
- Exercise 3: `CallerRunsPolicy` can run blocking tasks directly on the EventLoop, causing lag.
- Exercise 4: `System.nanoTime()` for duration; lightweight recorder, clear timer ownership, clean shutdown.
- Exercise 5: `pendingTasks` does not measure outbound pending bytes; inspect watermarks/writability and producer queues.
- Exercise 6: enforce quotas before scheduling tasks: bounded mailboxes, demand, or upstream credit.
- Exercise 7: if worker queue rises ahead of p99 while lag remains low, investigate downstream/business pool first.

## 19. Conclusion

Netty serves many Channels with relatively few I/O threads, so **thread count**, **pending tasks**, and **EventLoop scheduling lag** must be read together. Thread count reflects executor structure and lifecycle; `pendingTasks` reflects one implementation-specific backlog; lag measures whether tasks run on schedule.

Reliable observability distinguishes the EventLoop queue from worker, broker, and outbound queues; measures lag via nonblocking probes; keeps telemetry cardinality low; and validates behavior with integration tests. Combining GC/CPU, Channel writability, and business p99 avoids misdiagnosis and pointless thread inflation.

Most importantly in operations, turn numbers into action at the right layer: **never block the EventLoop, bound backlogs, measure queue waits, handle slow clients, and protect dependencies**, instead of watching only thread counts or average CPU.

### References

- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — EventLoopGroup](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html).
- [Netty 4.1 API — SingleThreadEventExecutor](https://netty.io/4.1/api/io/netty/util/concurrent/SingleThreadEventExecutor.html).
- [Netty 4.1 API — NioEventLoopGroup](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html).
- [Java SE 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()).
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/).
