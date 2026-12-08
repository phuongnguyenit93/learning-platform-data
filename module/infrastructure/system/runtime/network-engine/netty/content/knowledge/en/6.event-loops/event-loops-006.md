# Choosing the Number of EventLoops Based on Load and Resources

## 1. The Problem: How Many EventLoops Are Enough?

A Netty server serves 20,000 open TCP connections. Should you create 20,000 threads? Should you set the **EventLoop** count to the CPU count, double the CPU count, or raise it to 100 just in case of traffic spikes?

There is no single fixed number that fits every workload. **Connection count** is important for sizing memory, sockets, file descriptors, and system limits, yet it **does not directly determine the EventLoop count**. What drives the required EventLoop count far more strongly is **how much work actually executes on the I/O threads, how load is distributed, available CPU resources, and latency targets**.

For example, 20,000 connections sending only a heartbeat every minute differ dramatically from 20,000 connections each decoding thousands of messages per second. Even a handful of extremely busy connections can saturate their EventLoops while the rest of the system sits idle.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, the goal is building asynchronous network clients and servers with **Netty**, understanding **EventLoop**, **Channel**, pipeline handlers, codecs, TCP/UDP transports, managing **ByteBuf**, reference counting, backpressure, TLS, testing with **EmbeddedChannel**, and avoiding blocking EventLoops. This lesson in the **EventLoop** chapter shows how to **choose, measure, and tune EventLoop counts** based on data rather than guessing from a single formula.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why **one EventLoop serves many Channels** and why connection count does not equal thread count.
2. Distinguish the roles of **boss EventLoopGroup**, **worker EventLoopGroup**, and **business executor**.
3. Estimate callback CPU load from message rate and per-message processing time, and recognize the limits of that estimate.
4. Pick a grounded starting configuration, run benchmarks, and read **throughput**, **p95/p99 latency**, CPU, memory, queues, writable state, and error metrics.
5. Recognize scenarios where adding EventLoops does not help: blocking handlers, insufficient CPU quota, hot Channels, overloaded databases, or slow-reading clients.

## 2. What Does the EventLoop Count Represent?

A Netty **EventLoop** manages I/O events and scheduled tasks on an event executor; in common implementations such as **NioEventLoop**, it is backed by **one thread**. Multiple **Channels** are registered to the same EventLoop. During the normal life of a registered Channel, its I/O callbacks execute as scheduled on its corresponding EventLoop.

~~~mermaid
flowchart TB
    L["Listening Channel :9000"] --> B["Boss EventLoop"]
    B -->|accept and register| W["Worker EventLoopGroup"]
    W --> E1["EventLoop #1"]
    W --> E2["EventLoop #2"]
    W --> E3["EventLoop #3"]
    E1 --> C1["Channels A, D, G..."]
    E2 --> C2["Channels B, E, H..."]
    E3 --> C3["Channels C, F, I..."]
    C1 --> P1["Child ChannelPipeline"]
    C2 --> P2["Child ChannelPipeline"]
    C3 --> P3["Child ChannelPipeline"]
~~~

For a TCP server using **ServerBootstrap.group(bossGroup, workerGroup)**:

- **Boss group** serves the **listening Channel**, accepting new TCP connections and handing child Channels to the worker group. One boss EventLoop is normally a solid starting point for **one listening socket**; increase it only with technical justification and measurements.
- **Worker group** performs I/O on **accepted SocketChannels**, invokes pipelines, encodes/decodes, and runs callbacks on the EventLoop schedule. When people say "choosing the EventLoop count for connection processing load," they typically mean tuning the **worker group thread count**.
- **Business executor** is a separate pool for certain CPU-heavy or blocking tasks when needed; **do not confuse** it with the worker EventLoopGroup.

A server with a single EventLoop can still maintain many sockets. Conversely, raising the count to 16 EventLoops does not automatically make a single Channel process its callbacks in parallel across 16 threads.

### Channel–EventLoop Affinity

When a child Channel is registered, Netty chooses an EventLoop in the group to manage that Channel. Common EventLoopGroups distribute Channels using an executor chooser, yet **an even distribution of Channel counts does not mean an even distribution of work**: one Channel sending 50,000 messages/sec can be heavier than 5,000 Channels just holding idle connections.

**Do not assume increasing thread count will split a hot Channel across multiple EventLoops.** If the bottleneck lies in a single Channel's traffic, examine the protocol design, offload computation to a bounded executor, or shard connections/load at a higher level.

### What Costs Does Increasing EventLoop Count Introduce?

Every thread incurs stack memory, runtime structures, task queues, wake-up overhead, and scheduling cost. More threads contending over limited CPU also trigger context switching, reduce cache locality, and increase latency jitter. Adding EventLoops only helps when there is parallelizable I/O work and **available CPU headroom**.

## 3. Do Not Use Connection Count as a Formula for Thread Count

Compare four workloads:

| Scenario | Connections | Activity per connection | Primary concern |
| --- | ---: | --- | --- |
| IoT heartbeat | 40,000 | One small heartbeat every 30–60 seconds | Sockets/memory, timeouts, bursts when devices send together |
| Realtime game/chat | 10,000 | Many messages/sec, small payloads | Codecs, high callback rate, latency and fairness |
| Data-streaming proxy | 2,000 | Large byte streams, varying client speeds | Bandwidth, buffers, partial writes, backpressure |
| Sync DB-backed API | 500 | Each message triggers a 100 ms query | Business blocking, executor/DB pools, timeouts |

There is no simple rule saying "more connections require more EventLoops." In the last example, adding I/O EventLoops cannot substitute for isolating blocking database calls. In the proxy example, network bandwidth and slow clients may become limits before CPU.

Connection count still drives **file descriptors/handles**, kernel socket memory, buffers, TLS state, Channel objects, and application structures. Those resources must be sized **independently** of the EventLoop count.

## 4. Factors That Determine the Initial Configuration

### 4.1. Actual CPU Allocated to the Process

**Runtime.getRuntime().availableProcessors()** or **NettyRuntime.availableProcessors()** reports the processor count visible to the JVM/Netty in its environment. This figure can be affected by container CPU quotas/cpusets, JVM flags, and runtime settings. It is an **input for experimentation**, not necessarily the host's full physical core count, nor a guarantee that the process can run that many threads at 100% simultaneously.

For instance, a host has 32 cores, but the application container only has a quota of roughly 4 CPUs. Creating 64 I/O threads does not turn the container into 64 CPUs. Check **actual allocated CPU**, CPU throttling, and contention with other components.

The system may also consume CPU for **TLS encryption/decryption**, codecs, GC, logging, business pools, HTTP clients, kernel networking, and co-located processes. Not every core is dedicated exclusively to EventLoops.

### 4.2. Message Rate and Callback Cost

Measure **messages/s**, total bytes/s, payload size distribution, and actual CPU time spent on:

- Receiving and dispatching inbound I/O.
- Framing, decoding/encoding, and validating data.
- Lightweight business handlers running directly on the EventLoop.
- Writing/flushing, ChannelFuture callbacks, and scheduled tasks.
- Pipeline TLS if executed in the I/O context.

**Do not count network or blocking database wait time as useful CPU.** Waiting still stalls the EventLoop if called synchronously, but the fix must target eliminating blocking—not assuming you simply need more EventLoops.

### 4.3. Latency Targets and Load Distribution

Two configurations can achieve the same average throughput while differing sharply in **p99 latency**. While an EventLoop is busy running callbacks for one Channel, other Channels on the same loop must wait. Bursts, GC pauses, synchronous logging, and a "hot" handler can create long latency tails.

Therefore, define a concrete **SLO**, such as p99 application response time below a chosen threshold under the target workload; that threshold must come from product requirements. Do not optimize solely for peak requests/sec.

### 4.4. Transport and Operating System

**NioEventLoopGroup** uses Java NIO. On supported platforms, **EpollEventLoopGroup** (Linux) and **KQueueEventLoopGroup** (macOS/BSD) leverage native transports and their corresponding socket options. Native transports can alter I/O overhead, yet **there is no rule that native EventLoop counts must always be larger or smaller than NIO**.

Across Netty versions, native details can vary. Before comparing benchmarks, keep **Netty version, JVM, OS, CPU quota, codecs, TLS, and socket options** fixed.

## 5. CPU Estimation Model for I/O EventLoops

A useful estimate for **workloads where callbacks genuinely consume CPU** is:

\[
W = \lambda \times S_{\mathrm{cpu}}
\]

\[
\rho_{\mathrm{avg}} \approx \frac{W}{N}
\]

Where:

- \(\lambda\): messages or units of work served per second.
- \(S_{\mathrm{cpu}}\): average **CPU seconds** consumed on the EventLoop per unit of work, including dispatch/codec/handler cost if measurable.
- \(W\): EventLoop CPU seconds required per wall-clock second (in **CPU-core equivalents**).
- \(N\): number of EventLoop threads able to run in parallel on available CPU.
- \(\rho_{\mathrm{avg}}\): ideal average utilization per EventLoop assuming **evenly distributed load**, ignoring overhead and variance.

This is a **directional model for choosing test points**, not an exact Netty sizing calculator. CPU time depends on payloads, cache behavior, TLS, codecs, and resource contention; the number of I/O events does not necessarily equal the number of application messages. Moreover, load concentrated on a single Channel is not split evenly across N loops.

### Hand-Calculation Example

Suppose a realistic benchmark shows:

- 100,000 messages per second.
- Each message consumes an average of **40 microseconds of CPU** on the I/O EventLoop, including decoding and lightweight handling.
- Enough CPU is allocated for at least eight I/O threads to run concurrently, and the workload is relatively evenly distributed.

Then:

~~~text
Total CPU needed per second = 100,000 × 0.000040 s = 4 CPU-s/s

N = 4 EventLoops:   ideal average load ≈ 4 / 4 = 100%
N = 8 EventLoops:   ideal average load ≈ 4 / 8 =  50%
N = 12 EventLoops:  ideal average load ≈ 4 / 12 ≈ 33%
~~~

**Do not immediately conclude "12 is definitely better than 8."** If the machine only has a CPU quota of 6, or the workload has lock contention, adding threads creates no extra CPU. When the EventLoop count is excessive, overhead can even degrade real results.

### Why Averages Can Mislead

Suppose 8 EventLoops share a workload, but one single Channel produces 30,000 messages/s at 40 µs/message:

\[
30{,}000 \times 40\,\mu s = 1.2\ \text{CPU-s/s}
\]

This single Channel already requires more than **100% of one EventLoop thread's capacity**. Even if the group-wide average is below 50%, the EventLoop serving the hot Channel will saturate. Adding more EventLoops **will not split that Channel's callbacks**. You may need to reduce per-message EventLoop cost, offload CPU work, shard the workload across multiple valid connections/partitions, or adjust the protocol design.

### Conclusion on Using the Model

Measure CPU work, calculate a candidate range to test, and then decide using **actual throughput, p95/p99 latency, event-loop lag, CPU, and overload metrics**. Never treat the estimate as a mandatory default setting.

## 6. How Many Boss and Worker EventLoops Should You Choose?

### Boss Group

For **one TCP listening socket**, starting with **one boss EventLoop** is reasonable. The boss accepts connections and registers child Channels with workers. If the acceptor does its job quickly, increasing boss threads provides no clear benefit to message processing on child Channels.

A larger boss count is only worth considering when there are **multiple listening Channels**, special server topologies, or measurements proving accept is a bottleneck that the architecture can alleviate with more boss threads. Do not assume you need equal boss and worker counts.

### Worker Group

There are two sensible starting strategies:

1. **Use Netty's default** and measure. In **Netty 4.1.x**, the common default for **MultithreadEventLoopGroup** is based on **2 × available processors**, with a minimum of one thread, unless overridden by system properties such as **io.netty.eventLoopThreads**. That is an implementation/version-specific default, not a universal law of optimal thread count.
2. **Set worker threads explicitly** based on expected CPU allocated to I/O—for example starting around available CPUs in the test environment, then testing **fewer / roughly equal / more** variants for comparison. A service with very light I/O work sometimes needs fewer threads; heavier workloads or different processing distributions may yield different results.

In Netty 4.1, **new NioEventLoopGroup(workerCount)** sets the number of I/O threads in the group. **new NioEventLoopGroup()** uses Netty's default policy. Do not confuse the **default thread count** with the **host's physical CPU count**.

### A Diagnostic Table, Not a Fake Benchmark

| Observed symptom | Should you immediately increase worker EventLoops? | Priority action |
| --- | --- | --- |
| Low I/O CPU, good latency, many idle sockets | Usually no | Keep it simple; check memory/sockets/timeouts |
| I/O threads evenly busy, CPU still available, poor p99 | Worth testing | Increase in a controlled way and re-benchmark |
| Process/quota CPU saturated, high throttling | Usually won't help | Optimize codecs, reduce CPU, cap load, or add CPU |
| One EventLoop hot while other loops are idle | Not necessarily | Identify hot Channels/handlers and load skew |
| Handler makes synchronous JDBC/HTTP calls | Not the primary fix | Offload blocking work; bound executors/queues |
| Outbound queues grow due to slow-reading clients | Does not fix root cause | Backpressure, memory bounds, throttle producers |
| Only accept/bind fails due to system limits | Not directly | Check backlog, fd limits, OS resources and errors |

## 7. Netty 4.1 Example: Configuring Worker Threads from a Runtime Parameter

The following TCP line server creates **one boss EventLoop** and a worker EventLoop count read from **-Ddemo.ioWorkers=N**, falling back to **NettyRuntime.availableProcessors()** as an **empirical starting point**. Clients send a UTF-8 line terminated by **newline**, and the server replies **ACK**.

**Do not treat the default in this example as an optimal recommendation for every environment.** Configuration should evolve based on load measurements. To run in a Java project, include compatible Netty 4.1.x modules (a small practice project can use the **io.netty:netty-all** artifact of a single version).

**EventLoopSizingServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.NettyRuntime;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class EventLoopSizingServer {
    static final int MAX_LINE_BYTES = 4 * 1024;

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            // Handler must be fast: no JDBC/sleep/HTTP blocking.
            ctx.writeAndFlush("ACK " + message + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int workerThreads = Integer.getInteger(
            "demo.ioWorkers", NettyRuntime.availableProcessors());
        if (workerThreads < 1) {
            throw new IllegalArgumentException(
                "demo.ioWorkers must be >= 1");
        }

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup(workerThreads);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("stringDecoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("stringEncoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            Channel server = bootstrap.bind(
                    new InetSocketAddress("127.0.0.1", 9000))
                .sync()
                .channel();

            System.out.println("Boss=1, worker=" + workerThreads);
            System.out.println("Server listening on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

Run in a suitable environment, for example:

~~~text
java -Ddemo.ioWorkers=2 EventLoopSizingServer
java -Ddemo.ioWorkers=4 EventLoopSizingServer
java -Ddemo.ioWorkers=8 EventLoopSizingServer
~~~

This illustrates JVM argument syntax: when running an application with dependencies and build tools, use the appropriate classpath or project run command. Trials **must run sequentially**, because all bind **127.0.0.1:9000**; do not run three servers simultaneously on the same port.

### Why Does the Example Use One Boss?

**ServerBootstrap.group(bossGroup, workerGroup)** uses the first group to operate the parent/listening Channel and the second group for child SocketChannels. **ReplyHandler** runs on each child Channel's EventLoop; **workerThreads** bounds the number of I/O threads servicing the server's child Channels.

**ServerBootstrap.handler(...)** (if used) only adds handlers to the parent Channel; **childHandler(...)** builds the pipeline for client sockets. Since the goal is processing line messages from clients, framing and business handlers must go into **childHandler**.

### Why Is There No Blocking in the Example?

**bind(...).sync()** and **closeFuture().sync()** run on the **main thread**, so they are valid for synchronizing startup/shutdown waiting. Inside **channelRead0**, the application only works with a String and sends the reply asynchronously; it does not call **sync()**, **await()**, **Thread.sleep(...)**, DB queries, or network waits.

**LineBasedFrameDecoder** handles message boundaries over the **TCP byte stream**. One socket read may carry part of a line or multiple lines; that does not break the number of messages delivered to the handler once the codec has enough data. With **UDP**, each datagram has its own boundary and there is no TCP-style child SocketChannel accept step.

### What Else Does a Real Configuration Need?

The example binds only **loopback** for practice. If deployed to an external network, add **TLS/SslHandler**, authentication, timeouts, request size limits, connection limits, controlled logging, and backpressure policies. Simply increasing EventLoops **does not substitute for security or operational requirements**.

## 8. Process for Measuring and Tuning EventLoop Counts

A meaningful benchmark must first define a **representative workload** and **SLO**. The following process works with **NIO** or native transports, provided all configuration variables other than worker thread count remain fixed.

### Step 1 — Describe Workload and Resources

Record:

- TCP/UDP connection counts, idle connection ratio, new connections per second.
- Messages/sec, bytes/sec, size distribution, read/write ratio, bursts, and hot Channel count.
- Codec/framing, whether TLS is enabled, whether data is compressed.
- Effective CPUs/container quota, RAM, file descriptor limits, JVM heap/direct memory, Netty version, JDK, OS, and transport.
- Ratio of business work executed directly on the EventLoop vs. offloaded.

### Step 2 — Establish a Repeatable Baseline

Run the default or a sensible explicit value, warming up the JVM and application. Collect multiple runs under comparable conditions and avoid mixing warmup data with main measurements.

Create load tiers: **low**, **expected load**, **peak**, and **controlled overload**. Never test only 1,000 connections and extrapolate to a production configuration of 100,000 connections with a different traffic pattern.

### Step 3 — Sweep Worker Values Deliberately

For example, if the baseline is 4, sequentially test **2, 4, 6, 8** or a range fitting your CPU quota and measurements. Keep everything else fixed. As load rises for each configuration, identify where p99 degrades sharply, errors/timeouts climb, or throughput stops improving.

### Step 4 — Read Multiple Metrics Together

| Metric | Why it is needed | Interpretation hint |
| --- | --- | --- |
| Successful throughput | Actual serving capacity | High throughput with high error rates is not an improvement |
| p50, p95, p99 latency | Measures latency tail | p99 worsens when some EventLoops/Channels stall |
| Process CPU & quota throttling | Detects compute ceiling | Once CPU is saturated, adding threads may only increase scheduling |
| EventLoop scheduling delay | Measures delay for tasks waiting to run | High when loops are busy, blocked, or during GC |
| GC pauses & heap/direct memory | Identifies memory pressure | More threads and backlog can drive allocations |
| Active Channels & connection failures | Evaluates accept/connection limits | Do not confuse socket limits with I/O thread count |
| Outbound writability, queues & send failures | Evaluates slow clients/backpressure | Queues grow even while CPU remains idle |
| Decoder errors, request timeouts, TLS failures | Service quality | Identify which layer produces errors |

Netty has no completely portable "% busy for every EventLoop" metric in its public API. You can measure **scheduled task delay**, read implementation-specific executor metrics where supported, and inspect a profiler/JFR to see which threads are busy in codecs, TLS, logging, or business code. **Do not measure scheduling delay by submitting blocking tasks to the EventLoop.** Keep instrumentation overhead low during benchmarks.

### Step 5 — Conclude Based on Explicit Bounds

Pick the **smallest configuration that meets the SLO with adequate headroom** under the target workload, rather than the configuration with the largest EventLoop count. Document the decision, baseline metrics, CPU quota, transport, and load profile. Re-benchmark whenever the service changes codecs, TLS, traffic patterns, or resources.

### Hypothetical Sample Data for Practicing Interpretation

The table below contains **simulated illustrative numbers**, not an actual Netty benchmark:

| Worker EventLoops | Valid throughput (req/s) | p99 latency | Process CPU | Notes |
| ---: | ---: | ---: | ---: | --- |
| 2 | 30,000 | 65 ms | 48% of total quota | I/O loops may be the bottleneck |
| 4 | 51,000 | 24 ms | 73% of total quota | Clear improvement |
| 8 | 53,000 | 21 ms | 91% of total quota | Small marginal gain |
| 16 | 51,500 | 34 ms | 98% of total quota | Overhead/contention may be appearing |

With this hypothetical dataset, **4 or 8** are candidates for deeper verification depending on SLO and headroom. Do not jump immediately to **8** as optimal: verify why CPU/latency shifted, test peak spikes, and repeat measurements. Never use these illustrative numbers as production configuration guidance.

## 9. Blocked EventLoop: Adding Threads Only Masks Symptoms

Common incorrect example:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    // Wrong on EventLoop: synchronous JDBC can block for hundreds of ms.
    String reply = database.lookupSync(request);
    ctx.writeAndFlush(reply + "\n");
}
~~~

If a worker EventLoop handles 500 Channels, one long blocking call on one Channel delays the remaining Channels. Increasing EventLoop count can spread connections across more loops to shrink the blast radius, yet **does not fix the root cause** and can amplify concurrent DB queries beyond what the database can handle.

### Moving Blocking Work to a Bounded Executor

The snippet below illustrates logic for a handler receiving a **String**; **businessPool** is a **ThreadPoolExecutor with bounded threads and queue**, created and lifecycle-managed externally:

~~~java
// Snippet inside channelRead0(ctx, request), not a standalone class:
try {
    businessPool.execute(() -> {
        String result;
        try {
            result = database.lookupSync(request); // Business thread.
        } catch (Exception failure) {
            result = "ERROR";
        }

        final String reply = result;
        // Return Channel manipulation back to ctx's executor.
        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(reply + "\n");
            }
        });
    });
} catch (java.util.concurrent.RejectedExecutionException overloaded) {
    ctx.writeAndFlush("BUSY\n");
}
~~~

**Constraints that must be preserved:**

1. **Bounded executor** for threads and queue, with a proper rejection policy. Never use **CallerRunsPolicy** for blocking tasks submitted from an EventLoop, as that can force the EventLoop itself to execute the rejected blocking task.
2. **Timeouts and cancellation**: queued tasks may keep running after the Channel closes. Deadlines and proper cleanup/cancellation are required.
3. **Response ordering**: two tasks on the same Channel may finish out of order. If the protocol requires order, attach request IDs or reorder results.
4. **ByteBuf ownership**: the example offloads an immutable String. If offloading a ByteBuf, transfer ownership or **retain/release** per contract; the inbound handler may auto-release the buffer right when the callback ends.
5. **Protect downstream**: if the DB connection pool is the limit, throttle in-flight queries. More I/O threads do not create more DB connections or external service capacity.

Netty offers **DefaultEventExecutorGroup** to bind specific handlers to another executor via **pipeline.addLast(group, handler)**. This mechanism is useful in appropriate cases, yet it does not waive the requirements to **bound work, manage ordering, enforce timeouts, and manage executor lifecycles**.

## 10. Hot Channels, Fairness, and Skewed CPU Distribution

A **worker EventLoop** usually serves many Channels, but CPU usage does not distribute evenly by itself:

~~~text
Worker EventLoop #1: Channel A (very busy) + B + C  -> high p99
Worker EventLoop #2: Channels D + E + F             -> idle headroom
Worker EventLoop #3: Channels G + H + I             -> idle headroom
Worker EventLoop #4: Channels J + K + L             -> idle headroom
~~~

If **Channel A** decodes huge payloads continuously, EventLoop #1 may fall behind on other callbacks. Adding EventLoop #5 will not move or split A; a Channel stays bound to its EventLoop for the duration of its registration.

Mitigation strategies:

- **Shrink callback time:** keep framing/validation fast, avoid needless allocations or logging.
- **Extract pure heavy CPU work:** move it to a bounded business pool where appropriate, keeping I/O logic short; account for ordering and ownership.
- **Bound work per Channel:** message size limits, pending message caps, rate limits, and anti-monopolization policies.
- **Distribute load at the application layer:** multiple shards/partitions or multiple connections when semantics permit; never try to force a single TCP Channel to run callbacks concurrently on multiple EventLoops.
- **Measure skew:** CPU profilers, thread dumps when needed, handler latency, and per-peer message rates help pinpoint hot spots.

**Increasing worker count can improve fairness across connections with relatively independent load**, yet cannot fix a single long callback monopolizing an EventLoop.

## 11. How Do Backpressure, TLS, Codecs, and Transport Affect Sizing?

### 11.1. Backpressure Does Not Disappear by Adding EventLoops

When clients read slowly, pending outbound writes accumulate in Netty and application queues. **Channel.isWritable()** reflects writability according to Netty's mechanics/thresholds, including **WriteBufferWaterMark**. Applications should use **channelWritabilityChanged(...)**, bound pending bytes/messages, and intentionally slow or close producers.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Signal to resume sending from a bounded queue if work remains.
        // Do not dump all pending messages onto the Channel at once.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

This only shows the callback shape, not a complete backpressure algorithm. **isWritable()** does not confirm the peer read the data. The **ChannelFuture of writeAndFlush** reports the Netty/transport write outcome, not a business acknowledgment.

**AUTO_READ=false** can be used to throttle inbound reads in suitable architectures, but there must be a condition to **re-enable reading** when capacity recovers. With TCP, stopping reads exerts flow control down the stack; with UDP, datagrams may be dropped if receive queues overflow. A high EventLoop count does not guarantee zero UDP packet loss.

### 11.2. Codecs and ByteBuf

Pipelines with **LengthFieldBasedFrameDecoder**, **ByteToMessageDecoder**, or application codecs can consume significant CPU and memory allocations. If payloads contain complex data, measure decoder CPU and cap message sizes before raising EventLoop counts.

**ByteBuf** may use direct memory and reference counting. **SimpleChannelInboundHandler** automatically releases inbound messages after the callback by default. When an async task retains a ByteBuf past the callback or forwards a buffer outbound, **retain()/release()** ownership must be exact. Increasing EventLoop counts does not fix reference-count leaks or double releases.

### 11.3. TLS and Native Transports

**SslHandler** performs TLS handshakes and encryption/decryption in the pipeline. TLS can significantly raise CPU per message, changing \(S_{\mathrm{cpu}}\) in the sizing model. Benchmark **with TLS enabled** if production uses TLS. Never use unencrypted TCP echo results to size worker counts for real HTTPS/TLS systems.

**NioEventLoopGroup**, **EpollEventLoopGroup**, and **KQueueEventLoopGroup** have different runtime costs depending on the platform. When switching transports, re-measure with the same workload and Netty version; a native transport does not automatically mean fewer EventLoops are needed.

## 12. Pipeline Testing with EmbeddedChannel and Unit Test Limits

**EmbeddedChannel** is used to test handlers and codecs in memory; it **does not open real sockets** and does not spawn a `NioEventLoopGroup` matching server configuration. Therefore, never use `EmbeddedChannel` unit test results to determine optimal worker thread counts.

The JUnit 5 test below verifies that the sample handler from Section 7 processes two separate line messages arriving in **a single ByteBuf**. Place the test in the same package as **EventLoopSizingServer** so it can access the nested **ReplyHandler**:

**EventLoopSizingServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EventLoopSizingServerTest {
    @Test
    void twoLinesProduceTwoResponses() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(EventLoopSizingServer.MAX_LINE_BYTES),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new EventLoopSizingServer.ReplyHandler());

        ByteBuf first = null;
        ByteBuf second = null;
        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "PING\nPONG\n", StandardCharsets.UTF_8));

            first = channel.readOutbound();
            second = channel.readOutbound();
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("ACK PING\n",
                first.toString(StandardCharsets.UTF_8));
            assertEquals("ACK PONG\n",
                second.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (first != null) {
                first.release();
            }
            if (second != null) {
                second.release();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test verifies framing/handler correctness and cleans up outbound ByteBufs. To validate **EventLoop count** choices, you need **integration/load tests over real sockets**: multiple Channels, varying message rates, different `workerThreads` values, measuring CPU and p99. When testing event-loop lag, generate representative load and measure from multiple angles; a test running a single EmbeddedChannel does not reflect thread contention, kernel queues, or OS scheduling.

## 13. Common Mistakes When Sizing

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| "50,000 connections require 50,000 EventLoops." | One EventLoop serves many Channels | Size by actual I/O work and resources |
| "Worker count must always be 2 × CPU." | That may be a version default, not optimal for every workload | Start with default or a measured baseline, then benchmark |
| "Adding enough threads cures blocking handlers." | I/O threads still block; downstream can overload | Offload blocking work with bounded executors/queues |
| "Low average CPU means every EventLoop is idle." | A hot Channel skews load heavily | Monitor per-thread/per-peer metrics and p99 |
| "More EventLoops always mean lower latency." | Scheduling, cache, and context switching add overhead | Compare under the same workload, CPU quota, and SLO |
| "Non-TLS benchmarks apply to TLS servers." | TLS alters CPU, memory, and handshakes | Benchmark with production codecs and TLS |
| "`isWritable()` measures EventLoop CPU." | Writability tracks the write path and outbound queue | Measure latency, CPU, profiler, and queues separately |
| "Using EventLoops makes the whole system thread-safe." | Multiple Channels/EventLoops and business pools can run concurrently | Define ownership and synchronize shared state |
| "More workers make the database faster." | DB connection pools/CPU/I/O are independent limits | Cap concurrency and measure downstream |
| "EmbeddedChannel tests prove optimal thread settings." | EmbeddedChannel does not run real sockets or I/O workers | Load-test with TCP/UDP sockets and production-like resources |

## 14. Practice Exercises and Self-Check

### Exercise A — Sizing by CPU

A Netty server handles **80,000 messages/s**, each consuming an average of **25 µs CPU** on the EventLoop (measured on a representative workload):

1. Compute \(W\) in CPU-s/s.
2. Estimate \(\rho_{\mathrm{avg}}\) with 2, 4, or 8 worker EventLoops, assuming evenly distributed load and sufficient CPU.
3. If the container only has a 2-CPU quota, explain why increasing from 4 to 8 workers creates no additional real CPU capacity.
4. List at least three factors that make real numbers differ from predictions.

*Hint:* \(W = 80{,}000 \times 25\,\mu s = 2\) CPU-s/s. With 4 EventLoops, ideal average utilization is about 50% **if** enough CPU is allocated, no other bottlenecks exist, and load is evenly spread.

### Exercise B — Detecting a Hot Channel

There are eight worker EventLoops; average process CPU is only 40%, yet **EventLoop #2** stays near 100% and p99 for one group of clients spikes. One TCP connection sends 30,000 messages/s, each requiring 40 µs on the EventLoop.

Calculate that connection's CPU load, explain why adding eight more EventLoops may not help, and propose three ways to cut EventLoop cost or validly partition the workload.

### Exercise C — Empirical Configuration Trials

Run the Section 7 server with **2**, **4**, and **8** worker EventLoops in a controlled environment. Send line messages at fixed connection/load levels. Build a table containing valid throughput, p95/p99, process CPU, error rate, and event-loop scheduling delay; explain your final choice based on SLO. Do not fabricate metrics if you have not run measurements.

### Exercise D — Blocking Handlers and Downstream Limits

A handler makes synchronous JDBC calls taking 200 ms. Diagram an architecture with **I/O EventLoop → bounded business executor → DB pool → return result to Channel**. Explicitly address a full queue, Channel closing before the query finishes, two responses completing in reverse order, and cleanup requirements.

### Exercise E — Backpressure

A server has 5,000 clients; 100 of them nearly stop reading responses. Describe how **WriteBufferWaterMark**, **isWritable()**, **channelWritabilityChanged(...)**, bounded buffers, and producer throttling cooperate to avoid memory growth. Explain why simply raising worker EventLoops from 8 to 32 does not solve slow-reading clients.

### Self-Check Questions

1. Why can the number of **Channels** be much larger than the number of **EventLoop threads**?
2. How do the roles of **boss** and **worker** in `ServerBootstrap` differ?
3. What factor does the common default thread count in Netty 4.1 depend on, and why is real measurement still necessary?
4. How many CPU-s/s does 100,000 messages/s × 40 µs CPU/message correspond to?
5. What happens when one Channel is hot while other EventLoops are idle?
6. Why does container CPU quota matter more than host physical core count when sizing?
7. Why is a plaintext TCP echo benchmark insufficient to pick EventLoop counts for a service using TLS and multiple codecs?
8. When should work be moved to a business executor, and why must the queue be bounded?
9. Why is **EmbeddedChannel** useful for codecs yet unable to measure `EventLoopGroup` performance with real sockets?
10. For slow clients, how does **backpressure** differ from **increasing `workerThreads`** in objective?

**Completion criteria:** Learners know how to compute a starting point from workload and effective CPU, distinguish boss/worker/business executors, explain hot Channels and blocking handlers, benchmark worker counts to compare **throughput, p95/p99, CPU, queues, and errors**, and never treat connection counts or a default formula as an absolute answer.

## 15. References

- **Netty 4.1 — EventLoopGroup / EventLoop:** https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html and https://netty.io/4.1/api/io/netty/channel/EventLoop.html.
- **Netty 4.1 — NioEventLoopGroup:** https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html.
- **Netty 4.1 — ServerBootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html.
- **Netty 4.1 — MultithreadEventLoopGroup:** https://netty.io/4.1/api/io/netty/channel/MultithreadEventLoopGroup.html, for reference on default EventLoop thread count configuration.
- **Netty 4.1 — NettyRuntime:** https://netty.io/4.1/api/io/netty/util/NettyRuntime.html, to see how Netty detects available processors.
- **Netty 4.1 — WriteBufferWaterMark:** https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html.
