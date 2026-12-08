# Evaluating Transports by Measurement Instead of Assuming Native Is Always Faster

## 1. Why Should You Not Assume Native Transport Is Always Faster?

In Netty, the **transport** is responsible for connecting `Channel` and `EventLoop` to the operating system's I/O mechanism. When building asynchronous clients/servers, teams often debate between **Java NIO transport** and **native transports** like Epoll (Linux) or KQueue (macOS/BSD on platforms supported by the Netty version used).

A seemingly logical conclusion is: *"Epoll/KQueue runs closer to the OS, so it definitely has lower latency and higher throughput than NIO."* That conclusion **is unsubstantiated**. In many JVMs on Linux, the Java NIO `Selector` implementation may also leverage OS polling mechanisms such as epoll. Thus, the real difference between Netty NIO and Netty native **is not simply** "has epoll" vs. "no epoll"; it depends on implementation, overhead, features, workload, version, configuration, and environment.

For the **RUNTIME_NETWORK_ENGINE_NETTY** module, this lesson aims to provide a **repeatable evaluation methodology** when deploying TCP/UDP, `EventLoop`, `ChannelPipeline`, codecs, `ByteBuf`, backpressure, and TLS. Selection criteria must rest on **successful throughput, latency distribution, resource consumption, error rates, and operational stability**, never on a transport's name.

After this lesson, you should be able to:

- Explain where native transports differ from Java NIO and which differences are worth measuring.
- Design NIO/Epoll or NIO/KQueue comparisons with identical workloads and equivalent configurations.
- Measure p50/p95/p99, success throughput, CPU, memory, connection churn, queues, and stability.
- Interpret results without mistaking dropped errors, reduced effective load, or altered test conditions for higher throughput.
- Choose a transport, document the evidence, and plan a fallback when native is unavailable.

## 2. Which Transports Are Being Compared?

### 2.1. Java NIO, Epoll, and KQueue

| Netty Transport | Typical classes | Platform | Characteristics to understand |
| --- | --- | --- | --- |
| **Java NIO** | `NioEventLoopGroup`, `NioServerSocketChannel`, `NioSocketChannel`, `NioDatagramChannel` | Runs on OSes/JVMs with compatible Java NIO. | Uses JDK's Java NIO `Selector` and channels; easy to maintain portability. |
| **Native Epoll** | `EpollEventLoopGroup`, `EpollServerSocketChannel`, `EpollSocketChannel`, `EpollDatagramChannel` | Linux, with native library matching architecture/distribution. | Netty invokes native mechanisms via JNI; may expose Linux-specific features or optimizations. |
| **Native KQueue** | `KQueueEventLoopGroup`, `KQueueServerSocketChannel`, `KQueueSocketChannel`, `KQueueDatagramChannel` | macOS/BSD platforms supported by the Netty/native artifact used. | Leverages kqueue; requires matching native binary and OS. |

**Never compare Epoll on Linux machine A directly against KQueue on macOS machine B to conclude which transport is better.** Differences in OS, kernel, CPU, NIC, and JVM overwhelm the "transport" variable. Valid comparisons are **NIO vs. Epoll on the same Linux** or **NIO vs. KQueue on the same supported platform**.

Also distinguish two concepts commonly called "native":

1. **Native transport:** handles socket/event loop I/O, such as Epoll or KQueue.
2. **Native TLS provider:** implements TLS cryptography, such as OpenSSL via a compatible library.

Switching both transport and TLS provider simultaneously **changes two variables**. To isolate transport impact, keep the TLS provider, cipher suites, and TLS policy identical first.

### 2.2. What can native bring besides performance?

Some native transports offer socket options or OS mechanisms that the Java NIO transport does not expose identically, depending on Netty version and platform. For instance, Linux-specific socket options may justify using Epoll even when raw throughput benchmarks differ little.

Yet native also brings costs:

- Must ship **native artifacts matching OS/CPU architecture** and exact version aligned with related Netty modules.
- Must verify availability at startup and handle missing libraries or incompatibility.
- Adds native code paths and dependencies to maintain, test, upgrade, and troubleshoot.
- May still require keeping an NIO configuration for running in other environments.

Thus, the decision has two axes: **mandatory features** and **measured performance value**. If a native-only feature is a design requirement, selection can follow feature needs; if the goal is solely performance optimization, benefits must be proven through measurement.

## 3. Fundamentally, What Must Be Measured?

Evaluating a transport should never rely on a single requests/second number. At minimum, track three groups: **client outcomes**, **server resources**, and **stability and limits**.

| Group | Metric | Meaning |
| --- | --- | --- |
| Client outcomes | **Success throughput** (requests/s, messages/s) | Number of requests/messages completing **successfully** per second. |
| Client outcomes | **p50/p95/p99 latency**, or p99.9 given enough samples | End-to-end latency, including queueing and processing time. |
| Client outcomes | Errors, timeouts, refused, connection resets | A "fast" config that drops requests may fail requirements. |
| Client outcomes | Offered load vs. achieved load | How much the client attempted to send vs. how much the server actually completed. |
| Resources | CPU per core, CPU time/request | CPU efficiency; does it save CPU at the same throughput? |
| Resources | Heap, direct memory, RSS, GC | Memory pressure, especially with pooled `ByteBuf` and TLS. |
| Resources | Context switches, syscall/perf counters when available | Clues to differences inside the event loop and kernel. |
| I/O/Netty | EventLoop lag, callback duration, queue depth | Are handlers blocking or queues backing up? |
| I/O/Netty | Outbound pending bytes, `isWritable()` | Are peers/network creating backpressure? |
| Network/OS | Byte/s throughput, retransmissions, drops, fd/socket count | Is the bottleneck at the NIC, TCP, or kernel resources? |
| Operations | Startup success, native availability, crashes/fallback | Is the transport reliable in the deployment environment? |

**Define latency before measuring:** e.g., "from when the client finishes sending a request until the client receives and decodes the matching response." Never treat `channelRead0()` execution time as full end-to-end latency. A succeeded `ChannelFuture` after `writeAndFlush()` also does not prove the peer finished processing the message.

**Define throughput with clear units:** 5,000 messages/s at 1 KiB payload differs from 5,000 messages/s at 128 KiB payload. Beyond requests/s, report payload goodput (useful data bytes/s) and actual network interface traffic.

## 4. Formulating a Falsifiable Hypothesis

Before starting a benchmark, write a concrete hypothesis. For example:

> On the same Linux host, same JVM/Netty version, same pipeline, and 10,000 open TCP connections, Epoll reduces average CPU by at least 10% while handling 40,000 echo messages/s, with p99 latency no more than 5% higher than NIO and no increase in error rate.

This hypothesis can be measured and **falsified**. If CPU drops only 1–2% while run-to-run variance is 4%, a significant gain is not proven. If CPU drops yet p99 doubles, that configuration may violate SLOs.

For lab work, you can set acceptance criteria:

- At the same **offered load**, success throughput and errors/timeouts are fully reported.
- Below saturation, compare **p50/p95/p99** and CPU time per successful request.
- At high load, determine **the maximum load still meeting SLOs**; do not use a peak RPS with a high error rate.
- Repeat across multiple runs, check result variance, and publish the configuration.
- Adopt native if improvements are operationally meaningful or required features demand it, without introducing deployment risks outweighing the gain.

Thresholds like 10% and 5% in the hypothesis are **example decision bars**, not universal Netty rules.

## 5. Designing a Fair Experiment

### 5.1. Change only one primary variable

An experiment comparing NIO and Epoll must match on:

1. **Server host:** CPU model, actual cores and container quotas, RAM, NIC, kernel, CPU governor, and process resource limits.
2. **Runtime:** JDK vendor/version, Netty version, heap/direct-memory limits, garbage collector, and JVM flags.
3. **Application:** identical protocol, framing decoder, codecs, `ChannelPipeline`, handlers, business logic, and error policy.
4. **EventLoop:** identical **boss/worker thread counts**, bind setup, socket counts, and connection counts.
5. **Socket options:** timeouts, `TCP_NODELAY`, `SO_KEEPALIVE`, send/receive buffers, watermarks, and shared options.
6. **Security:** TLS on or off; if on, identical TLS provider, certificates, cipher suites, protocol version, and connection reuse rate.
7. **Workload:** identical payload distribution, read/write ratio, arrival rate, connection count, ramp-up, warm-up, and measurement duration.
8. **Environment:** identical network path, client load generator, background load, and resource limiting policies.

In particular, **never compare 1-thread NIO defaults against 8-thread Epoll** and conclude "Epoll is faster." That test changes both transport and concurrency level.

### 5.2. Distinguish connection count from in-flight requests

A workload with 30,000 idle TCP connections and 100 requests/s differs entirely from 30,000 connections continuously sending payloads. Explicitly report:

- Open connection count; active/idle ratio.
- Planned requests/messages sent per second.
- Requests currently in-flight.
- Request/response sizes and how long connections stay open.
- Load distribution across connections (uniform vs. a few very "hot" connections).

In a steady-state system, **Little's Law** serves as a consistency check:

\[
L = \lambda W
\]

Here `L` is the average number of requests in the system, `λ` is the average request completion rate, and `W` is the average time a request spends in the system. For example, 20,000 requests/s with a **mean** latency of 50 ms implies around 1,000 in-flight requests. This **is not TCP connection count**. Do not plug p99 into `W`.

### 5.3. A minimal workload matrix

| Category | Connections | Payload | Load | What to observe |
| --- | ---: | --- | --- | --- |
| Baseline latency | 100 | 64 B request / 64 B response | Low, below saturation | Per-message overhead, p50/p99. |
| Many idle sockets | 20,000 | Few messages, periodic heartbeat | Very low per connection | Memory/socket, idle event loop cost, connection stability. |
| Many active sockets | 10,000 | 1 KiB / 1 KiB | Stepped increases | CPU, throughput, lag, fairness, p99. |
| Large payload | 1,000 | 64 KiB / 64 KiB | Enough to stress bandwidth | NIC, copies, direct memory, backpressure. |
| Connection churn | 1,000–5,000 open | Small request | Increasing connects/disconnects per sec | Accept/connect latency, fds, handshakes. |
| Slow consumer | 1,000 | Large response | Client reads responses slowly | Outbound pending, `isWritable()`, memory. |
| TLS-heavy | 5,000 | 1 KiB / 1 KiB | Both connection reuse and churn | Handshakes, crypto CPU, latency. |

These numbers are **illustrative scenarios**; adjust to fit your test hardware. Do not force 20,000 connections when the client host or descriptor limits cannot handle them and then blame the transport for failures.

## 6. Netty TCP Server Example Switchable Across NIO/Epoll/KQueue

This example aims to keep **the exact same business handler and pipeline**, changing only the `EventLoop` group and server `Channel` type. The demo receives TCP frames formatted as **4-byte big-endian length + payload** and echoes back the payload with header. Inbound payload is capped at 64 KiB.

The example uses familiar **Netty 4.1.x** APIs. When running Epoll or KQueue, the project needs the matching native transport artifact version and OS/CPU classifier. The Java code below requires the relevant Netty modules on the compile classpath; do not make native artifacts for other OSes an unnecessary runtime requirement.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.ServerSocketChannel;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import java.util.Locale;

public final class CompareTransportsServer {

    enum Kind { NIO, EPOLL, KQUEUE }

    private static EventLoopGroup newGroup(Kind kind, int threads) {
        switch (kind) {
            case NIO:    return new NioEventLoopGroup(threads);
            case EPOLL:  return new EpollEventLoopGroup(threads);
            case KQUEUE: return new KQueueEventLoopGroup(threads);
            default: throw new IllegalArgumentException("Unsupported " + kind);
        }
    }

    private static Class<? extends ServerSocketChannel> serverChannel(Kind kind) {
        switch (kind) {
            case NIO:    return NioServerSocketChannel.class;
            case EPOLL:  return EpollServerSocketChannel.class;
            case KQUEUE: return KQueueServerSocketChannel.class;
            default: throw new IllegalArgumentException("Unsupported " + kind);
        }
    }

    private static void checkAvailable(Kind kind) {
        if (kind == Kind.EPOLL && !Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Epoll unavailable", Epoll.unavailabilityCause());
        }
        if (kind == Kind.KQUEUE && !KQueue.isAvailable()) {
            throw new IllegalStateException(
                "KQueue unavailable", KQueue.unavailabilityCause());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        if (args.length < 1 || args.length > 3) {
            System.err.println("Usage: nio|epoll|kqueue [port] [workers]");
            return;
        }

        Kind kind = Kind.valueOf(args[0].toUpperCase(Locale.ROOT));
        int port = args.length >= 2 ? Integer.parseInt(args[1]) : 9000;
        int workers = args.length >= 3 ? Integer.parseInt(args[2]) : 4;

        if (workers < 1) throw new IllegalArgumentException("workers < 1");
        checkAvailable(kind);

        // Same 1 boss, same worker count across all three modes.
        EventLoopGroup bossGroup = newGroup(kind, 1);
        EventLoopGroup workerGroup = newGroup(kind, workers);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(serverChannel(kind))
                .option(ChannelOption.SO_BACKLOG, 512)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                65_540, 0, 4, 0, 4
                            )
                        );
                        ch.pipeline().addLast(new LengthFieldPrepender(4));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf payload) {
                                    // Echo preserves bytes without heavy processing.
                                    // Inbound auto-releases after callback:
                                    // retain so outbound holds 1 reference.
                                    ctx.writeAndFlush(payload.retain())
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE
                                       );
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel listener = bootstrap.bind(port).sync().channel();
            System.out.printf("Transport=%s, port=%d, workers=%d%n",
                              kind, port, workers);
            listener.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully().sync();
            bossGroup.shutdownGracefully().sync();
        }
    }
}
```

**Points to understand from the code:**

1. `newGroup(kind, threads)` and `serverChannel(kind)` swap both **EventLoopGroup and Channel implementation** from the same transport. Never pair `NioEventLoopGroup` with `EpollServerSocketChannel`.
2. `checkAvailable()` verifies native support and captures failure causes for diagnostics. In a production app needing fallback, you might revert to NIO per policy; **for benchmarking, fail and log configs that cannot run rather than silently falling back** and mislabeling results as Epoll/KQueue.
3. Identical `ChannelPipeline`, `LengthFieldBasedFrameDecoder`, `LengthFieldPrepender`, and `ByteBuf` handler keep business code changes out of the runs.
4. `SimpleChannelInboundHandler<ByteBuf>` auto-releases input after callback. `payload.retain()` transfers one reference to outbound; do not manually release again right after `writeAndFlush()`.
5. Calling `writeAndFlush()` **per frame** keeps flushing behavior identical across the three transports. This is not proven to be the fastest setup; to compare batching, run **a separate experiment**.
6. `sync()` is only used on the main thread to bind/await close. EventLoop callbacks never invoke blocking waits.
7. This demo is not a production server yet: it lacks authentication, TLS, rate limiting, connection/in-flight limits, full overload handling, and metrics.

Example startup commands after compiling and preparing the right classpath:

```text
# On machines supporting Java NIO:
java CompareTransportsServer nio 9000 4

# On Linux with Netty Epoll native artifact available:
java CompareTransportsServer epoll 9000 4

# On environments supported by KQueue native artifact:
java CompareTransportsServer kqueue 9000 4
```

Run **one mode at a time** on the same port, stopping and restarting cleanly between runs; never start two servers simultaneously on different addresses/ports and treat that as an identical experiment. Inside containers, verify libc/architecture, kernel capabilities, and the classifier actually packaged in the artifact. Netty and native module versions must match.

### 6.1. Why not auto-select transport from OS name?

Reading `os.name` and assuming `Linux → Epoll` or `Mac → KQueue` can still fail: missing native JAR, mismatched architecture, library link failure, restricted container, or unsupported version. Check `Epoll.isAvailable()`, `KQueue.isAvailable()`, and `unavailabilityCause()` and make an explicit choice. Some systems may prefer NIO for portability and lower operational overhead even when native is available.

## 7. Measuring Two Ways: Equal Offered Load and Equal Service Level

### 7.1. Equal offered load to compare serving capacity

Suppose a client sends **30,000 requests/s** to two setups with 5,000 connections and 512-byte payloads:

- NIO: completes 29,990 requests/s, p99 = 45 ms, timeouts 0.03%.
- Epoll: completes 29,985 requests/s, p99 = 43 ms, timeouts 0.05%.

These numbers are **hypothetical**. A 2 ms p99 difference may lie within measurement noise. Before concluding, run multiple iterations, compare result distributions, and inspect CPU, connection drops, GC, and network.

If the second config reaches 60,000 peak RPS with 15% errors, whereas the first holds steady at 50,000 RPS with 0.1% errors, you **cannot** say the second transport serves better simply because generated/attempted requests per second were higher.

### 7.2. Equal success throughput to compare resource cost

Hold steady around **25,000 successful requests/s** at the same latency SLO, then measure:

- CPU utilization and CPU time/request.
- Heap/direct memory, GC, and RSS.
- Context switches, EventLoop busy time, and pending outbound bytes.
- Error rates and stability over sustained runs.

For example, if NIO needs 3.8 equivalent CPU-cores at that load while Epoll needs 3.2 equivalent cores without hurting latency, that indicates **Epoll may save CPU** for the tested workload. Still repeat runs and check other conditions.

Estimating CPU time/request:

\[
\text{CPU ms/request}
  = \frac{\text{CPU seconds consumed}}{\text{successful requests}} \times 1000
\]

For instance, 320 CPU-seconds over 100 seconds with 2,500,000 successful requests: `0.128 ms CPU/request`. This sums CPU time across cores, **which differs** from wall-clock end-to-end latency. If the server includes TLS or other business work, both runs must preserve those components.

### 7.3. Keep enough samples for tail latency

p99 requires sufficient observations. With 1,000 requests, the "slowest 1%" contains only ~10 samples; p99 values swing wildly. Record sample count, duration, percentile method, and timeouts. If a load generator logs only "successes" and ignores timeouts, latency distributions will look artificially good.

**Coordinated omission:** in closed-loop tests, clients wait for a reply before sending the next request. When the server slows down, actual request rate drops, under-sampling the stall. To evaluate latency under a fixed arrival rate, use timed open-loop load generation or tools with proper correction; still count requests failing to finish on time.

## 8. Proper Experiment Sequence to Find Root Causes

A workable procedure includes:

1. **Record configuration:** OS/kernel, CPU, NUMA, cgroup CPU quota, RAM, NIC, JDK, GC, Netty/native artifacts, TLS, worker count, socket options, pipeline, and payload.
2. **Verify functionality:** each transport starts, binds/connects, echoes frames accurately, leaks nothing, closes connections cleanly, and handles errors equivalently.
3. **Warm-up:** run long enough for JIT/class loading, allocator pools, and connections to stabilize; exclude warm-up from main reports.
4. **Baseline:** run at low offered load with near-zero queuing delay and errors; verify the client generator is not saturated.
5. **Step load up:** e.g., 10k → 20k → 30k → 40k messages/s, measuring each step long enough with steady-state intervals.
6. **Test diverse profiles:** small/large messages, few/many connections, connection churn, slow-reading peers, TLS on/off as a separate sub-experiment.
7. **Repeat:** interleave NIO–native across runs (e.g., A/B/B/A) to reduce thermal drift, JIT effects, background noise, and time-dependent variance.
8. **Report statistics:** median or mean across runs, spread, p50/p95/p99 per run, error rate, CPU/memory, and observed limits.
9. **Verify bottlenecks:** if NIC or DB is already saturated, switching transports rarely helps meaningfully; measure around the bottleneck.
10. **Decide:** weigh gains against SLOs and deployment cost, with a fallback/rollback plan.

Do not chase "max RPS" at any cost. A repeatable result **in the SLO-compliant load region** is far more useful than an unstable peak point.

### 8.1. Controlling the load generator

Load generators also have event loops, sockets, CPU, and bandwidth. Running both server and client on the same machine makes them compete for resources. Even on separate machines, the client can hit CPU, file descriptor, ephemeral port, NAT, or NIC limits before the server. Measure **offered rate, achieved rate, and client-side errors** to confirm the generator actually delivers the intended load.

For long-lived TCP connections, distinguish **connect rate** from **message rate**. If a benchmark connects–sends one message–disconnects repeatedly, results are dominated by accept, TCP handshake, and TLS handshake rather than byte-processing throughput on established connections.

### 8.2. CPU and container conditions

In containers, CPU quotas can throttle a process even when `top` does not show every core busy. If worker EventLoop threads far exceed the CPU quota, context switching and tail latency can climb. Record:

- Actual allocated CPUs; core pinning/affinity if used.
- Container CPU throttling and scheduling delays.
- Frequency scaling state and background jobs.
- NUMA locality on multi-socket CPU machines.
- JVM GC and pauses.

Do not just change `EventLoopGroup` and glance at `process CPU %` without context.

## 9. Illustrative Results Table: Reading Numbers Properly

The table below contains **hypothetical numbers for learning purposes**, not an executed Netty benchmark. Both transports were tested on **the same Linux**, same hardware/JVM, and same 1 KiB TCP echo workload, 5,000 connections, four EventLoop workers.

| Offered RPS | Transport | Success RPS | p50 | p99 | Errors/timeouts | Equivalent CPU |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 10,000 | NIO | 9,999 | 3.8 ms | 18 ms | 0.01% | 1.2 cores |
| 10,000 | Epoll | 9,999 | 3.7 ms | 17 ms | 0.01% | 1.2 cores |
| 30,000 | NIO | 29,985 | 7.0 ms | 70 ms | 0.05% | 3.3 cores |
| 30,000 | Epoll | 29,991 | 6.5 ms | 54 ms | 0.03% | 3.0 cores |
| 45,000 | NIO | 37,800 | 65 ms | 940 ms | 16% | 4.0 cores |
| 45,000 | Epoll | 40,500 | 58 ms | 740 ms | 10% | 4.0 cores |

Sample analysis:

- At 10,000 RPS, results are nearly identical; no worthwhile evidence to change.
- At 30,000 RPS, Epoll shows potential CPU and p99 savings; **repeat across multiple runs** to confirm the gap exceeds noise.
- At 45,000 RPS, **both** suffer heavy errors; never pick this operating point for a high-reliability service even though Epoll's success RPS is slightly higher.
- If the SLO is `p99 < 100 ms` and errors < 0.1%, find **the maximum load meeting both conditions** and compare across transports; this table lacks enough load steps to pinpoint the exact maximum.

Report sample counts and cross-run variance. A single table from one run is an investigative clue, not proof that native is **always** faster.

## 10. ByteBuf, Codecs, and Backpressure Must Remain Equivalent

### 10.1. ByteBuf and reference counting

Two transports may use different allocators/buffer strategies depending on configuration. To isolate transport differences, keep **the same allocation policy** (e.g., `ctx.alloc()` and `ByteBufAllocator` setup), frame limits, and message lifecycles.

In `SimpleChannelInboundHandler<ByteBuf>` from the example above:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf payload) {
    // Handler auto-releases input after callback by default.
    // retain() is for outbound, preventing use-after-release.
    ctx.writeAndFlush(payload.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

Without `retain()`, handler auto-release would leave outbound referencing freed memory. Conversely, retaining without a releasing consumer causes leaks. Ownership bugs can make one transport appear slower due to memory pressure; fix correctness bugs before analyzing performance.

Direct/pooled `ByteBuf` can have different costs than heap/unpooled buffers. Changing direct allocators, codecs, `copy()`, `slice()`, or message-size distributions alongside transport invalidates causal attribution.

### 10.2. Backpressure does not vanish when using native

If clients send requests faster than the server, or peers read responses slowly, data can accumulate:

```mermaid
flowchart LR
    C["Producer / client"] --> I["Inbound Channel"]
    I --> D["Decode / Handler"]
    D --> Q["Outbound pending ByteBuf"]
    Q --> S["Socket / slow-reading peer"]
    Q -. "high watermark" .-> B["isWritable() = false"]
    B --> P["Throttle / bounded queue / reject"]
    P -. "backpressure" .-> C
```

`Channel.isWritable()` and `channelWritabilityChanged()` reflect outbound buffer watermarks. `WriteBufferWaterMark` is a **throttling signal**, not a hard cap on total memory. Beyond Netty queues lie business queues, executors, and client buffers. A native transport cannot keep a system safe if the application keeps creating unbounded messages.

When measuring slow-consumer scenarios, record pending bytes, non-writable transitions, direct memory/RSS, p99, and timeouts. If using `AUTO_READ=false` to limit inbound, ensure a re-enable policy exists that avoids protocol deadlock.

### 10.3. EventLoop must never be blocked

Both Epoll/KQueue and NIO use `EventLoop` to process many `Channel`s. If a handler runs synchronous JDBC, `Thread.sleep()`, `Future.get()`, `sync()` on the event loop, or excessive CPU work, connections sharing that loop will stall.

Therefore, native "not being faster" sometimes simply reflects a **bottleneck in business processing**, not the transport. Before tweaking native socket options, measure callback duration, event loop lag, executor queues, downstream timings, and GC. Offload blocking work to async APIs or bounded executors when needed, accounting for `ByteBuf` ownership and response ordering.

## 11. TLS, HTTP, WebSocket, and UDP Need Separate Scenarios

### 11.1. TLS is an independent variable

With TCP+TLS, `SslHandler` adds handshakes, encryption/decryption, session memory, and certificate validation. Reasonable transport comparisons typically include:

- **No-TLS scenario:** isolates I/O and framework layers.
- **Same-TLS-provider scenario:** measures production-like workloads with established connections.
- **TLS churn scenario:** measures handshakes/s, connection setup latency, and failure rates.

Do not switch from JDK TLS to OpenSSL solely for Epoll in your first test; that evaluates **transport + TLS provider**, failing to isolate transport. Clients must still verify certificates and hostnames properly; never disable security just for nicer numbers.

### 11.2. HTTP/1.1 and WebSocket

HTTP codecs, header parsing, aggregation, compression, WebSocket handshakes, and broadcast logic can dominate CPU/memory. If testing native with a 64 KiB `HttpObjectAggregator`, NIO must use the same limit. For large request bodies, aggregating whole messages in RAM ties numbers to allocator/GC behavior more than transport; test streaming separately.

WebSockets hold many long-lived connections. Measure **idle connections** separately from **active messages**, because 100,000 idle WebSocket connections do not equal 100,000 in-flight messages. An endpoint broadcasting to many users is also governed by slow-reading clients, buffer sharing, and backpressure.

### 11.3. UDP requires datagram-based success definitions

For UDP, use `NioDatagramChannel`, `EpollDatagramChannel`, or `KQueueDatagramChannel` depending on platform/version. UDP does not guarantee delivery, ordering, or deduplication. When comparing transports:

- Record **datagrams sent, received, lost, duplicate/out-of-order** if tracked by the protocol.
- Measure latency across received datagrams **without ignoring drop rate**.
- Keep datagram sizes, MTU, receive buffers, and batching equivalent.
- If the app implements retries/acknowledgments, include that overhead in the workload.

Do not extrapolate UDP conclusions from TCP benchmarks; message models and OS behavior differ.

## 12. Verify Functional Correctness Before Optimizing Transport

### 12.1. EmbeddedChannel tests the pipeline, not native transport

`EmbeddedChannel` lets you pass bytes/frames through decoders, handlers, and encoders in memory without opening sockets. This helps confirm **identical protocol logic** works properly before benchmarking. Simple example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

// Place inside a JUnit 5 test method.
EmbeddedChannel ch = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4)
);

ch.writeInbound(Unpooled.buffer(2).writeShort(0));
assertNull(ch.readInbound());  // Incomplete 4-byte header.

ByteBuf rest = Unpooled.buffer(7)
    .writeShort(5)
    .writeBytes("hello".getBytes(StandardCharsets.UTF_8));
ch.writeInbound(rest);

ByteBuf payload = ch.readInbound();
try {
    assertEquals("hello", payload.toString(StandardCharsets.UTF_8));
} finally {
    payload.release();
    ch.finishAndReleaseAll();
}
```

This logic test **does not** measure epoll/kqueue CPU, context switches, TCP retransmissions, syscalls, NIC, real TLS handshakes, or kernel scheduling. Real **socket integration tests** and load generators on actual platforms are needed to compare transports.

### 12.2. Minimum correctness suite before benchmarking

| Category | Cases to test |
| --- | --- |
| Framing | Split frames; two adjacent frames; empty frames; oversized frames; malformed headers. |
| Buffer ownership | No leaks, no double-releases, no use after auto-release. |
| Ordering | Request/response IDs and ordering match protocol spec. |
| Connection lifecycle | Connect, disconnect, reconnect, timeouts, peer reset, server shutdown. |
| Backpressure | Slow-reading peer, bounded queues, `isWritable()` response. |
| TLS | Handshake success/failure, certificate/hostname validation, session reuse. |
| Native readiness | `isAvailable()`, unavailability cause, predictable fallback configuration. |

For this guide, API comparisons and unit tests do not replace later dedicated Content QA. Still, a performance benchmark is meaningful only once the system **is already correct in protocol and memory lifecycle**.

## 13. Drawing Evidence-Based Selection Conclusions

A solid experimental record should read like:

> On Linux [kernel version], JDK [version], Netty [version], 4 EventLoop workers, 5,000 TCP connections, 1 KiB echo payload, no TLS: Epoll reduced median CPU by X% vs. NIO at 30,000 RPS offered load across N runs; p99 changed by Y ms with equivalent success rates. On the many-idle-connections workload, no significant difference was observed. Decision: use Epoll for profile A due to [measured benefit], keep NIO for profile B due to [portability/cost].

`X`, `Y`, and `N` are placeholders filled **after measuring**. Never plug in assumed numbers and report them as real results.

Decision table:

| Observed result | Usually sensible decision |
| --- | --- |
| Native significantly reduces CPU or improves p99 consistently across runs | Consider native for that platform, with availability checks. |
| Difference is smaller than experimental noise | Prefer the operationally simpler config; re-test if workload changes. |
| Native has better p50 yet worse p99/timeouts | Do not adopt hastily; investigate queues, GC, socket options, resources. |
| Native required for a specialized socket feature | Choose based on feature, adding tests and proper fallback. |
| NIO meets SLOs, cuts dependencies, runs cross-platform | NIO can be the right choice even when native is available. |
| Both saturate on network/DB/blocking handlers | Fix the bottleneck first, then re-evaluate transports. |

## 14. Practice Lab: Building a Verifiable Transport Evaluation Table

**Exercise A — design the measurement:** on a compatible Linux machine, select identical JVM/Netty versions, worker counts, and TCP echo pipeline, comparing `nio` and `epoll`. Run three profiles: few active connections, many idle connections, and many connections sending small messages. Step up offered RPS and repeat across multiple runs.

Report at least:

1. Hardware, OS, kernel, JVM, Netty/native dependencies, and event loop config.
2. Connection counts, planned send rate, success RPS, and errors/timeouts.
3. p50, p95, p99, sample counts, and measurement duration.
4. Equivalent CPU-cores, CPU ms/request, RSS, direct memory, GC.
5. Maximum load still meeting SLOs, variance across runs, and test limitations.
6. Transport selection decision backed by data; state clearly if results are inconclusive.

**Exercise B — sensitivity checks:** hold transport fixed and vary **one variable** at a time: worker count 2/4/8, payload size 128 B/4 KiB/64 KiB, TLS on/off, or slow-reading client. Label these clearly as **separate experiments** so differences are never misattributed to transport.

**Exercise C — prove native is not a silver bullet:** in a test environment, add a simulated 20 ms blocking handler or a 1,000 requests/s downstream limit; measure queues, p99, and success rate for both NIO and Epoll. Explain why swapping the socket polling mechanism cannot eliminate handler/downstream bottlenecks.

### Self-Check Questions

1. Why does NIO on Linux not mean "no epoll at the kernel level"?
2. When comparing NIO and Epoll, why must you keep the same `EventLoop` count and codec pipeline?
3. Why should both **offered RPS** and **success RPS** be reported?
4. Why is peak throughput with 10% request timeouts insufficient to prove one transport is better?
5. Can a 2 ms p99 gap between two single runs support a conclusion without repetition and noise analysis?
6. Are native transport and native TLS provider the same measured variable?
7. What do `Epoll.isAvailable()`/`KQueue.isAvailable()` check that `os.name` cannot tell you?
8. When a system has 50,000 idle connections, what additional metrics are needed besides connection count?
9. Why can `EmbeddedChannel` not evaluate kernel/NIC latency?
10. How can you explain a case where CPU drops yet p99 rises?
11. Why do backpressure and `ByteBuf` management remain critical with native transports?
12. When would you choose NIO even though native is installed and working?

**Takeaway to remember:** **native transport is an implementation choice, not a performance guarantee**. Only experiments keeping conditions equivalent — and reporting full success throughput, latency, errors, resources, and variance — reveal whether NIO or native fits a specific Netty system better.
