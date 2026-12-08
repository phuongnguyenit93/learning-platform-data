# EventLoop Count, Available CPU, and Resource Contention in Netty

## 1. The Real-World Performance Problem

Netty builds asynchronous network clients and servers around `Channel`, `ChannelPipeline`, and `EventLoop`. When a TCP server handles many connections, increasing the number of `EventLoop` threads sounds like an easy way to boost throughput. However, a 4-vCPU machine does not automatically run faster just because you create 16 or 64 event loops. Threads still have to share CPU time, caches, network bandwidth, memory allocators, and application resources.

The topic **"EventLoop count, available CPU, and resource contention"** focuses on three decisions: how many workers are needed to serve I/O, how much CPU capacity the machine actually provides (including containers), and where the bottleneck lies when p99 latency or throughput degrades.

After this lesson, learners can:

- Explain the relationship between `EventLoopGroup`, `EventLoop`, and `Channel`; distinguish connection count from thread count.
- Assess the logical CPUs visible to the JVM, CPU quota/cpuset, and the impact of throttling.
- Configure boss/worker counts and choose values via benchmarking rather than relying on a "magic formula."
- Identify blocking handlers, hot channels, lock contention, CPU oversubscription, GC, and write backlogs.
- Use measurements to validate optimizations while preserving reference counting, backpressure, and non-blocking event loops.

This lesson uses **Netty 4.1, Java, and TCP/NIO** as examples. The principles also apply to HTTP, UDP, WebSocket, TLS, and transports like epoll/kqueue; re-measure whenever changing the OS, protocol, or deployment setup.

## 2. How Does an EventLoop Manage Multiple Channels?

In a typical Netty server, the **boss group** accepts connections on the `ServerChannel`, while the **worker group** manages the accepted `SocketChannel`s. A `Channel` is registered with one `EventLoop`; in normal operation, non-offloaded events and handlers for that channel execute sequentially on that same event loop. One event loop can manage a great many channels; **Netty does not create one thread per connection**.

~~~text
                       TCP clients
                    /      |      \
                   v       v       v
                 ServerSocketChannel
                         |
              Boss EventLoop (accept)
                         |
                   Worker group
              +----------+----------+
              |          |          |
              v          v          v
          EventLoop 0 EventLoop 1 EventLoop 2
          Channel A   Channel B   Channel D
          Channel C   Channel E   Channel F
              |          |          |
       I/O readiness + scheduled task + pipeline callback
~~~

An `EventLoop` is executed by a single thread and cycles through I/O readiness events, queued tasks, and pipeline callbacks. Thus, at any given instant, **an EventLoop thread can execute only one piece of Java code on itself**. If `channelRead` for channel A blocks for 200 ms, channel C sharing EventLoop 0 may have to wait, even though C is unrelated to A.

More workers can increase parallelism **across channels**, but a single very hot connection can still be bottlenecked on one event loop if all its processing runs sequentially on that loop. Evenly distributing the number of connections also does not guarantee an even distribution of **CPU work**: one channel can generate more events than thousands of idle channels.

| Quantity | Means | Does Not Mean |
| --- | --- | --- |
| Number of `Channel`s | Number of connections/protocol objects currently served | Number of threads to create |
| Number of `EventLoop`s | Number of threads dispatching I/O and tasks in the group | Number of CPUs allocated to the application |
| Logical processors | Number of logical CPUs seen by the environment/JVM | Number of independent physical cores or guaranteed CPU quota |
| CPU utilization | Percentage of CPU capacity being consumed | A complete indicator of per-event-loop latency |

## 3. Understanding Available CPU Correctly

**Logical CPUs vs. physical cores:** CPUs with SMT/hyper-threading expose multiple logical processors that share parts of a core's execution resources. VMs and containers impose additional CPU limits. Therefore, saying "the machine has 32 CPUs" does not state how much CPU the service is actually permitted to use.

- **CPU quota:** cgroups limit CPU time per period. For example, in cgroup v2, `cpu.max` set to `400000 100000` means a quota equivalent to **4 CPUs**; `max 100000` indicates no hard quota is set via this parameter.
- **Cpuset/affinity:** restricts which logical CPUs the process is allowed to run on.
- **CPU weight/shares:** relative priority under contention, not equivalent to a hard quota.
- **CPU throttling:** once a group exhausts its quota, the OS can delay running threads until the next period; all workers with pending tasks must wait too.
- **Co-located CPU work:** workers share the CPU budget with GC, TLS, codecs, application executors, internal log collectors, and other tasks.

In Java, you can inspect the number visible to the JVM:

~~~java
int jvmVisibleProcessors = Runtime.getRuntime().availableProcessors();
System.out.println("JVM visible processors = " + jvmVisibleProcessors);
~~~

This value is an **input for choosing a baseline**, not a benchmark result. How well the JVM detects cgroups/cpuset depends on the JDK, update version, JVM flags, and environment. `-XX:ActiveProcessorCount=N` can be configured in deliberate cases. Cross-check the JVM-reported CPU count against quota, cpuset, actual CPU usage, and throttling metrics.

In Netty 4.1, the default thread count for an I/O group like `NioEventLoopGroup` (when no thread count is specified) is typically **2 × `NettyRuntime.availableProcessors()`**, minimum 1; the `io.netty.eventLoopThreads` system property can override the default. `NettyRuntime.availableProcessors()` has its own configuration mechanism and does not necessarily match `Runtime.getRuntime().availableProcessors()` printed above. Verify the effective group configuration for your application version rather than assuming 2 × CPU is optimal.

**A 4-CPU quota does not forbid creating more than 4 threads.** A service can have many threads sleeping or waiting on sockets/I/O. The performance issue is how many threads **want to be runnable simultaneously** and for how long, impacting the scheduler, caches, and latency.

## 4. Types of Resource Contention

| Phenomenon | Symptoms | Causes / Where to Check |
| --- | --- | --- |
| **CPU oversubscription** | Adding workers leaves throughput flat while p99 worsens and context switches rise | Total CPU time has hit quota; experiment with fewer workers or reduce CPU per event |
| **Hot channel / hot loop** | One event loop near 100% while many loops sit idle | One channel emits too many events or heavy work concentrates on one loop |
| **Blocking handler** | Many channels on the same loop slow down together | `Thread.sleep()`, `Future.get()`, JDBC, file I/O, synchronous HTTP calls, or locks |
| **Lock / shared pool contention** | Threads wait on `synchronized`, locks, or a small pool | Shared state, database connection pools, synchronous loggers, or overly long critical sections |
| **TLS / codec / CPU work** | Workers busy decrypting, compressing/decompressing, parsing large payloads | Optimize processing, limit payload sizes, consider offloading CPU-bound work |
| **GC / memory allocation** | Pauses, high allocation rates, jittery latency | Temporary object churn, `ByteBuf` lifecycle, direct memory, or heap sizing |
| **Network / write backlog** | `Channel.isWritable()` false, write queues grow, CPU may still have headroom | Slow-reading peer, saturated NIC/socket; apply backpressure and inspect network |

Different threads can still contend on the same globally locked cache or database connection pool. In that case, adding more event loops usually increases wait times rather than making the downstream resource serve faster.

**Wrong** example in a Netty callback:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    blockingDatabaseCall();  // May block for hundreds of milliseconds
    ctx.fireChannelRead(msg);
}
~~~

Even if host CPU has idle capacity, the event loop waiting on the database cannot serve other channels. Use asynchronous I/O APIs or offload blocking work to an executor with bounded threads and queue depth. Return results to the proper `ctx.executor()` when manipulating channel state. `DefaultEventExecutorGroup` can help move handlers to another pool, though you must still monitor its queue and overload behavior.

Do not offload every callback unconditionally: thread switching, task creation, synchronization, and data copying all have costs. When handing a `ByteBuf` to an async task, design `retain()/release()` carefully to prevent use-after-release and memory leaks, while preserving request ordering on the same connection.

## 5. CPU Demand Estimation Model

A simple estimate for the CPU capacity needed to serve a workload:

\[
D_{\mathrm{CPU}} = \lambda \times S_{\mathrm{CPU}}
\]

Where:

- \(\lambda\) is the number of events to process per second (events/s).
- \(S_{\mathrm{CPU}}\) is the average **actual CPU time used** per event (seconds/event), distinct from wall-clock time that includes I/O wait.
- \(D_{\mathrm{CPU}}\) has units of **CPU-seconds/second**, equivalent to the number of continuously active CPUs in an ideal model.

For example, a TCP service with **CPU quota = 4**, receiving **40,000 events/s** at an average cost of **50 microseconds of CPU/event**:

\[
40{,}000 \times 50 \times 10^{-6} = 2\ \text{CPU-seconds/second}.
\]

Preliminary CPU demand is \(2 / 4 = 50\%\) of the budget. If load rises to 80,000 events/s while per-event cost stays the same, demand becomes **4 CPU-seconds/second**, hitting the quota ceiling **before adding** GC, TLS, logging, or business processing. Increasing from 4 to 8 event loops does not turn a 4-CPU quota into 8 CPUs.

This is a directional model: real events vary in cost; large payloads, encryption, cache locality, syscalls, load skew, and bursts can make p99 much worse than averages predict. When one loop approaches 100% busy, new tasks can queue up even if process-wide CPU utilization has not reached 100%.

**Engineering takeaway from the model:** the event loop count governs how work is partitioned and scheduled, while the CPU quota determines the total CPU budget. Both must be checked.

## 6. Choosing an Initial EventLoop Count

There is no single optimal worker count for every server. The method should follow a verifiable loop:

1. **Determine the budget:** record quota, cpuset, JVM-visible logical CPUs, JDK, Netty version, transport, and co-located services.
2. **Classify the workload:** many idle connections vs. few very hot connections; small vs. large requests; TLS, codecs, CPU-bound vs. blocking business logic.
3. **Pick a baseline:** for a single-port TCP server, you can start with **1 boss event loop** and a worker count close to the actual CPU quota (e.g., 4 workers for a 4-CPU quota), then measure. This is a hypothesis, not a universal standard.
4. **Compare configurations side by side:** e.g., 2, 4, 6, 8 workers on the same 4-CPU quota; hold load, JVM, clients, network, and other variables constant.
5. **Select by SLO:** do not look only at peak throughput—inspect p95/p99, errors/timeouts, CPU headroom, throttling, lag, and memory.

The boss group typically needs only one thread to accept connections on a server with **a single listener**; do not assume boss count must equal worker count. A Netty client uses event loops for connect and I/O and does not necessarily separate boss and worker groups. Evaluation must reflect the application's actual role.

### Configuration Example with Netty 4.1

The TCP echo program below **explicitly specifies the worker count**, allowing configuration experiments. It illustrates thread-count configuration and reference counting, not a complete production echo server.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class EventLoopSizingServer {
    public static void main(String[] args) throws InterruptedException {
        int reportedCpu = Runtime.getRuntime().availableProcessors();

        // Run with: java -Dapp.netty.ioThreads=4 ...
        // Default here is an application baseline, not a pre-tuned optimum.
        int ioThreads = Integer.getInteger(
            "app.netty.ioThreads", Math.max(1, reportedCpu)
        );
        if (ioThreads < 1) {
            throw new IllegalArgumentException(
                "app.netty.ioThreads must be >= 1"
            );
        }

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(ioThreads);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf msg) {
                                    // SimpleChannelInboundHandler auto-releases
                                    // msg after callback. Retain a reference
                                    // for the asynchronous write operation.
                                    ctx.writeAndFlush(msg.retainedDuplicate());
                                }
                            }
                        );
                    }
                });

            // Block only on the main thread to wait for server run/close.
            // Never call sync()/await() inside EventLoop callbacks.
            ChannelFuture bound = server.bind(8080).sync();
            bound.channel().closeFuture().sync();
        } finally {
            // Request shutdown on both groups before awaiting completion.
            io.netty.util.concurrent.Future<?> stopBoss =
                boss.shutdownGracefully();
            io.netty.util.concurrent.Future<?> stopWorkers =
                workers.shutdownGracefully();
            stopBoss.sync();
            stopWorkers.sync();
        }
    }
}
~~~

Key points to understand in the example:

- `NioEventLoopGroup(ioThreads)` takes the thread count when the group is created. Changing `app.netty.ioThreads` later does not dynamically scale running workers.
- `SO_BACKLOG` controls part of the pending-accept connection queue; `TCP_NODELAY` affects TCP sending behavior. Neither replaces the worker count question.
- `SimpleChannelInboundHandler<ByteBuf>` automatically releases the inbound `msg` reference after `channelRead0`. `retainedDuplicate()` increments the reference count for the outbound write and prevents freeing the buffer before sending finishes. Switching to `ChannelInboundHandlerAdapter` requires revisiting ownership.
- Echoing can accumulate outbound data if the peer reads slowly; monitor `Channel.isWritable()`, watermarks, and peer read rate in tests instead of concluding a server is good merely because it holds many connections.
- Compare on `EpollEventLoopGroup`/`KQueueEventLoopGroup` if deployment uses those transports. Do not extrapolate NIO results directly to other transports.

### Many Connections Do Not Mean Many Event Loops

Suppose a server has 20,000 open sockets, with only 200 sockets actively sending requests. One event loop can multiplex a huge number of idle sockets; creating 20,000 threads would consume management and scheduler resources without increasing CPU budget. Conversely, one connection sending a massive stream can saturate a single loop even if the system has only a few connections total.

Evenly distributing channels across workers does not mean **compute load** is evenly distributed. If one channel generates 80% of the workload, adding workers usually does not cure the bottleneck on that channel. Re-examine task independence, stream/connection architecture, and protocol ordering requirements before parallelizing.

## 7. Measuring Signals of Resource Contention

| Metric | What Does It Indicate? | Diagnostic Question |
| --- | --- | --- |
| Messages/s, requests/s, bytes/s | Completed throughput | Did sustainable throughput increase after changing workers? |
| p50/p95/p99, timeouts/errors | Latency and service quality | Does p99 spike sharply right before saturation? |
| CPU usage, quota, throttled time | Whether CPU budget is exhausted | Is cgroup throttling occurring? |
| Per-thread CPU, thread dump, CPU profile | Work distribution and blocking points | Is only one loop hot, or are all loops hot/waiting on locks? |
| Event-loop scheduling delay | Task delay relative to expected time | Is the loop queuing tasks or blocked by slow callbacks? |
| Pending tasks, executor queue | Work waiting to execute | Does the queue grow steadily under constant load? |
| GC pauses, allocation rate, direct memory | Memory and GC causing latency jitter | Is there over-allocation or a reference counting bug? |
| Write backlog, packet drops/retransmits | Sending capacity and peer speed | Is the NIC, socket, or downstream congested? |

**Event-loop lag** can be estimated by scheduling a very lightweight measurement task on each event loop and comparing its actual execution timestamp with the expected deadline using a monotonic clock like `System.nanoTime()`. Export histograms/aggregates and keep the frequency low so measurement itself adds minimal load. Lag measures **time waiting to execute**, not callback CPU time.

When diagnosing with profiles/thread dumps, distinguish:

- **CPU-bound:** the loop is executing codecs, encryption, decompression, or long computations; improve CPU per event and consider offloading computation where appropriate.
- **Blocked:** the loop is waiting on `Future.get()`, `Thread.sleep()`, JDBC, file I/O, or locks; fix the code path blocking the loop.
- **External dependency:** database/API/connection pool cannot keep up; adding I/O workers will not speed up the external dependency.
- **Throttled:** tasks are ready to run, but the OS withholds CPU due to quota; adding threads will not increase total granted CPU.

If `Channel.isWritable() == false`, outgoing data may be outpacing consumption. Apply controlled backpressure, watermarks, and limits on pending volume. Only toggle `AUTO_READ` when you have a clear strategy to re-enable it and understand protocol impacts; avoid starving channels or buffering excessive data.

## 8. Designing a Benchmark to Select Configuration

Consider a Netty TCP service running in a container with a **4-CPU quota**, processing small payloads and returning results after lightweight decoding. To determine a suitable worker count, test `N = 2, 4, 6, 8` in **the exact same environment**. These are **test candidates**, not fixed recommendations.

1. **Keep comparison conditions constant:** same application code, JDK, Netty version, GC, memory limit, quota, cpuset, transport, TLS, clients, connection count, and payload size.
2. **Warm-up:** let JVM/JIT, connection pools, and network paths stabilize before recording numbers. Do not judge from the first few seconds.
3. **Step up load:** measure when the client sends 25%, 50%, 75%, 100%, and above target load; record both *sent* rate and *completed* rate so queued backlogs are not missed.
4. **Hold steady state:** run each load level long enough to observe GC, throttling, queue growth, and timeouts. Record p95/p99 histograms rather than averages alone.
5. **Repeat:** run multiple trials to reduce noise from host, network, and JVM variance. Look at overall trends and variance range.
6. **Choose by SLO:** for instance, accept only configurations with p99 below the business threshold, low error rates, non-growing backlogs, and remaining CPU headroom. If all values fail, investigate other bottlenecks.

Test at least **two load shapes**: (a) many idle connections with small bursts; (b) fewer hot connections with large frames/payloads. HTTP keep-alive, request pipelining (if used), WebSocket frames, or TLS handshakes can make costs very different from TCP echo.

### Measurement Recording Template

| Workers | CPU Quota | Sustainable Throughput | p99 | CPU Throttling | Event-Loop Lag | Notes |
| ---: | ---: | --- | --- | --- | --- | --- |
| 2 | 4 CPU | Measure actual | Measure actual | Measure actual | Measure actual | Fewer threads |
| 4 | 4 CPU | Measure actual | Measure actual | Measure actual | Measure actual | Baseline |
| 6 | 4 CPU | Measure actual | Measure actual | Measure actual | Measure actual | Increased parallelism |
| 8 | 4 CPU | Measure actual | Measure actual | Measure actual | Measure actual | Check oversubscription |

This table only illustrates the **data collection process** and contains no fabricated benchmark results. Looking only at throughput might lead you to pick a configuration that handles more requests at moderate load while causing p99 or timeouts to spike near saturation.

Do not use `EmbeddedChannel` to measure CPU/thread scheduling of `NioEventLoopGroup`: `EmbeddedChannel` is suited for unit testing codec logic, pipelines, inbound/outbound flows, simulated backpressure, and buffer lifecycles; it does not fully represent OS selectors, real sockets, NICs, or schedulers. Sizing `EventLoop count` requires end-to-end load testing on the target machine/VM/container.

## 9. Five Typical Diagnostic Scenarios

### A. CPU Near Quota; Increasing from 4 to 8 Workers Worsens p99

More threads sit in the runnable state without increasing available CPU time. Context switching and cache contention increase, quota exhausts sooner within each period, and tasks wait longer. Check throttled time, per-thread CPU, and context switches. Try reducing workers and CPU per event; propose increasing quota only when evidence shows the service genuinely needs more CPU capacity.

### B. Process CPU Is Low, Yet Some Requests Take Hundreds of Milliseconds

Low CPU does not rule out a loop hitting `Thread.sleep()`, waiting on `Future.get()`, or contending on a lock. Use thread dumps, event-loop lag, and per-handler timing to find the blocking point. Move blocking work to async APIs or a pool with a bounded queue, processing deadlines, and explicit rejection handling; never let executor queues grow unbounded.

### C. Only One Logical CPU Is Busy While Others Sit Idle

One very hot channel may be pinned to one event loop while other loops have little work. Do not arbitrarily execute multiple handlers for the same channel concurrently if the protocol requires ordering. You can offload independent computations off the loop, use multiple connections/streams if the protocol allows, or shard work by business key; verify ordering preservation and reference counting.

### D. Throughput Plateaus While Outbound Memory Grows

The bottleneck may be a slow-reading peer or a saturated link. Check `Channel.isWritable()`, write queue depth, retransmissions, and drain rate. Adding workers may cause data to pile up even faster. You need backpressure, watermarks, pending data limits, and `ByteBuf.release()` checks; memory leaks are not fixed by adding threads.

### E. Moving Handlers to `DefaultEventExecutorGroup` Still Results in Timeouts

Even though I/O loops are freer, the business executor's queue may be growing or business workers may be hitting the CPU quota. Measure queue wait, execution time, pending tasks, CPU, and external dependencies. For CPU-bound work, increasing threads beyond CPU capacity usually does not help. For blocking I/O, threads can exceed cores, but you must bound concurrency and avoid exhausting downstream connection pools.

## 10. Practice and Review Questions

**Exercise 1 — Identifying Real CPU.** A server has a 2-CPU quota on a 16-logical-CPU host. The app uses default `NioEventLoopGroup()` and a pipeline with TLS + JSON codec. Explain why 16 logical CPUs do not guarantee 16 CPUs for the service, how to check the actual worker count, and propose three worker configurations to benchmark along with accompanying metrics.

**Exercise 2 — Blocking the EventLoop.** In a test environment, have a handler call `Thread.sleep(100)` across multiple channels. Observe how other channels sharing the same EventLoop slow down; then replace it with a bounded-queue offload solution. Compare event-loop lag, p99, executor queue depth, and queue-full behavior. Never deploy the handler containing `sleep` to production.

**Exercise 3 — Connection-Shaped Load.** Test 2/4/8 workers on a 4-CPU quota in two cases: 1,000 active connections and 20,000 mostly idle connections. Measure throughput, p99, throttling, per-thread CPU, and network backlog; explain based on empirical signals without automatically attributing every difference to worker count.

**Exercise 4 — Protocol and Memory.** Pick an HTTP, custom TCP, UDP, or WebSocket pipeline. Mark short I/O steps, CPU-bound steps, blocking steps, locked state, backpressure points, and `ByteBuf` usage sites. Propose a safe offload design managing `retain()/release()` and message ordering.

**Reasoning question:** If increasing workers from 4 to 8 raises throughput by 3% but increases p99 by 80%, increases CPU throttling, and grows executor queues, which configuration would you choose? You cannot conclude from a single number alone; evaluate against SLOs, run multiple trials, and weigh the cost of extra workers before deciding.

## 11. Checklist Before Tuning EventLoops

- [ ] Identify JVM-visible CPUs, actual CPU quota/cpuset, CPU throttling, and the Netty transport in use.
- [ ] Verify actual boss/worker counts and whether configured by default or explicitly.
- [ ] Understand that each event loop serves many channels and one hot channel can bottleneck a loop.
- [ ] Handlers on EventLoops avoid `Thread.sleep()`, `Future.get()`, synchronous DB/file/network I/O, and long critical sections.
- [ ] Measurements exist for throughput, p95/p99, timeouts, per-thread CPU, event-loop lag, GC, pending tasks, and write backlog.
- [ ] Offload executors have bounded threads, bounded queues, and clear overload rejection policies.
- [ ] Offloading preserves required protocol ordering and `ByteBuf` ownership.
- [ ] Benchmarks include warm-up, representative load profiles, stable conditions, and repeat trials; do not use `EmbeddedChannel` as evidence for production I/O sizing.
- [ ] Final EventLoop count is chosen based on SLOs and measurements; re-measure after changing quota, CPU, payloads, TLS, codecs, or handlers.

**Key takeaway:** `EventLoop count` controls how I/O work is distributed and scheduled; **available CPU** sets the execution budget; and **resource contention** determines where time is lost. Netty performs well when handlers stay short, the pipeline manages buffers properly, backpressure works, and worker counts are chosen through measurement.
