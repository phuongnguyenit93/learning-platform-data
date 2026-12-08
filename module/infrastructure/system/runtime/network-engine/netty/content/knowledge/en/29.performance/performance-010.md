# Choosing Transport via Measurements on the Target Deployment Platform

## Objectives

In Netty, the transport determines how `Channel` and `EventLoop` use the operating system's I/O mechanisms. It can affect CPU cost, throughput, high-connection capacity, and latency under load, yet no transport is inherently fastest in every environment.

After this lesson, you can distinguish NIO, epoll, and kqueue; design fair benchmarks on **the target deployment platform itself**; measure p99, useful throughput, CPU, errors, and backpressure; and make an evidence-based choice aligned with SLOs and operational risk.

The context is an asynchronous TCP gateway built with Netty: `EventLoop` orchestrates connections, `ChannelPipeline` hosts codecs/handlers, `ByteBuf` holds data, and backpressure protects memory. The same measurement approach applies to UDP, though TCP and UDP should never be compared directly because their protocol semantics differ.

## 1. Transport Options and Platform Constraints

| Transport | Target Platforms | Typical Netty TCP Classes | Characteristics |
|---|---|---|---|
| **NIO** | Any OS supported by JDK/Netty | `NioEventLoopGroup`, `NioServerSocketChannel`, `NioSocketChannel` | Uses Java NIO `Selector`; portable, easy-to-deploy baseline. |
| **epoll native** | Linux and architectures with compatible native libraries | `EpollEventLoopGroup`, `EpollServerSocketChannel`, `EpollSocketChannel` | Uses Linux epoll; effectiveness depends on workload, kernel, and configuration. |
| **kqueue native** | macOS/BSD in supported Netty configurations | `KQueueEventLoopGroup`, `KQueueServerSocketChannel`, `KQueueSocketChannel` | Uses kqueue; benchmark against NIO on the same host/OS. |

Some Netty releases also provide an **io_uring**-based transport via a separate module. Its API status and support depend on the Netty version, kernel, and CPU architecture. Include it in experiments only after verifying documentation and native artifacts for your exact version.

**Transport does not replace business processing.** For example, a handler making synchronous database calls on the `EventLoop` slows down both NIO and epoll. Likewise, TLS, codecs, payload distribution, and `ByteBuf` reference counting can dominate the entire measurement. Resolve blocking bottlenecks and memory bugs before attributing performance to the transport.

The target platform encompasses OS, kernel, CPU architecture, JDK, Netty version, native dependencies, container image, and CPU quota. Linux containers share the host kernel; never extrapolate results from a macOS laptop to a Linux cluster.

### Checking Transport Availability

1. Pin exact JDK/Netty versions, native artifacts, and OS/CPU classifiers; ensure Netty module versions match.
2. Check `Epoll.isAvailable()` or `KQueue.isAvailable()` at startup; if unavailable, log the root cause via `unavailabilityCause()`.
3. In **benchmarks**, if epoll/kqueue is selected but unavailable, **fail fast**. Silently falling back to NIO mislabels the benchmark run.
4. In **production**, falling back to NIO may follow defined policy, provided you log and monitor the **actual running transport**.

Match `EventLoopGroup` with the `ServerSocketChannel` or `SocketChannel` belonging to the same transport. Never pair `EpollEventLoopGroup` with `NioSocketChannel` expecting valid results.

### Java Example: Decoupling Transport Selection from the TCP Pipeline

The example below is a transport selector. Applications must add their own `ServerBootstrap`, pipeline, and business handlers; platform-specific epoll/kqueue dependencies must be declared before compiling/running.

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.kqueue.KQueueSocketChannel;

import java.util.Locale;

public final class TransportSelection {
    public static final class Choice {
        public final EventLoopGroup boss;
        public final EventLoopGroup workers;
        public final Class<? extends ServerChannel> serverChannel;
        public final Class<? extends SocketChannel> clientChannel;

        Choice(EventLoopGroup boss, EventLoopGroup workers,
               Class<? extends ServerChannel> serverChannel,
               Class<? extends SocketChannel> clientChannel) {
            this.boss = boss;
            this.workers = workers;
            this.serverChannel = serverChannel;
            this.clientChannel = clientChannel;
        }

        public void shutdown() {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }

    public static Choice create(String requested, int ioThreads) {
        if (ioThreads < 1) {
            throw new IllegalArgumentException("ioThreads must be >= 1");
        }
        switch (requested.toLowerCase(Locale.ROOT)) {
            case "nio":
                return new Choice(
                    new NioEventLoopGroup(1),
                    new NioEventLoopGroup(ioThreads),
                    NioServerSocketChannel.class, NioSocketChannel.class);
            case "epoll":
                if (!Epoll.isAvailable()) {
                    throw new IllegalStateException(
                        "epoll unavailable", Epoll.unavailabilityCause());
                }
                return new Choice(
                    new EpollEventLoopGroup(1),
                    new EpollEventLoopGroup(ioThreads),
                    EpollServerSocketChannel.class, EpollSocketChannel.class);
            case "kqueue":
                if (!KQueue.isAvailable()) {
                    throw new IllegalStateException(
                        "kqueue unavailable", KQueue.unavailabilityCause());
                }
                return new Choice(
                    new KQueueEventLoopGroup(1),
                    new KQueueEventLoopGroup(ioThreads),
                    KQueueServerSocketChannel.class, KQueueSocketChannel.class);
            default:
                throw new IllegalArgumentException(
                    "Unknown transport: " + requested);
        }
    }
}
~~~

A server can read the choice from configuration:

~~~java
String name = System.getProperty("transport", "nio");
int threads = Integer.parseInt(System.getProperty("ioThreads", "4"));
TransportSelection.Choice selected = TransportSelection.create(name, threads);
try {
    // new ServerBootstrap().group(selected.boss, selected.workers)
    //     .channel(selected.serverChannel)
    //     .childHandler(samePipelineForEveryTransport);
    // Bind, run the load scenario, and await server shutdown.
} finally {
    selected.shutdown();
}
~~~

Example command to run a benchmark app **that integrates** the selector above (this is an illustrative JAR name, not a built-in Netty tool):

~~~bash
java -Dtransport=nio   -DioThreads=4 -jar netty-benchmark-server.jar
java -Dtransport=epoll -DioThreads=4 -jar netty-benchmark-server.jar
~~~

Run both trials **sequentially**, with identical configuration and on the same Linux host. On macOS/BSD where kqueue is supported, compare kqueue against NIO **on that same machine**. Never compare epoll results on Linux directly against kqueue on macOS and attribute the difference to the transport.

## 2. Define Workload and SLO Before Testing

Suppose a gateway must hold 20,000 TCP connections, receive 1 KiB messages, and return corresponding responses; at 30,000 requests/s it must keep p99 under 25 ms and timeouts below 0.1%. This is **one** specific profile, not representative of every Netty application.

Document beforehand: active vs. idle connections, open/close frequency, message size distribution, read/write ratio, request cadence, TLS usage, p99/p99.9 targets, acceptable error rates, CPU quota, and memory/network limits.

| Load Profile | Load Action | Key Signals |
|---|---|---|
| Many idle connections | Open very many connections, send few messages | Memory/connection, wakeup cost, baseline CPU |
| High-rate small messages | 128 B–2 KiB, many connections sending frequently | CPU/response, syscalls, p99/p99.9 |
| Large payloads, few connections | Streaming large blocks | Effective bandwidth, copy/buffering, NIC saturation |
| Connection churn | Continuous connect/close, TLS handshakes if used | Accept rate, errors, timeouts, connect time |
| Load exceeding capacity | Ramp offered load past saturation | Pending outbound, `isWritable()`, p99, errors, memory |

If production enables TLS, benchmarks selecting the transport must also enable TLS with identical cipher suites, TLS version, session resumption policy, and pipeline. A non-TLS run is useful only for diagnosing pure I/O costs and does not replace production measurements.

## 3. Measure Throughput Alongside Tail Latency and Resource Cost

Picking a transport solely by peak requests/s risks choosing a setup where p99 latency spikes sharply as queues fill. **At the same offered load**, collect all of these signals:

| Metric | Meaning and What to Record |
|---|---|
| **Offered load** | Rate the client intends to emit, separate from work actually processed. |
| **Completed ops/s or goodput** | Successful responses/sec or useful payload bytes/sec; never count timeouts as successes. |
| **p50, p95, p99, p99.9** | Client-side end-to-end latency, including wait time; keep raw histograms and sample counts. |
| **Timeouts, error rate** | Resets, protocol errors, bad responses, timeouts, and connection failures. |
| **CPU and quota** | Process/container CPU; normalize to allocated cores/quota, watch throttling and user/system time. |
| **GC / heap / direct memory** | Heap, direct buffers, GC pauses, connection count; detect `ByteBuf` leaks. |
| **Backpressure** | Fraction of time `Channel.isWritable() == false`, pending outbound bytes, and application queues. |
| **Network / OS** | NIC utilization, retransmissions, packet drops, socket errors, file descriptors, context switches. |

Measure latency from the client, starting from **when the request was scheduled** until a valid response arrives if the system has an independent request cadence. A closed-loop model (waiting for a response before sending the next request) self-throttles when the server slows down and easily masks queuing time—an effect known as **coordinated omission**. Use an open-loop generator or appropriate omission correction; always disclose the load model and latency calculation.

Plot three curves per transport: **offered load → completed ops/s**, **offered load → p99**, and **offered load → CPU**. The critical point is where saturation starts, p99 surges, or timeouts appear; measurements far below saturation may not reveal meaningful differences.

A few precautions to avoid false conclusions:

- If the **load generator's** CPU, network, or sockets saturate before the server, you are measuring client limits.
- Running server and generator on the same host creates CPU/cache/network contention; prefer a dedicated generator host with verified CPU and NIC headroom.
- p99.9 requires enough samples and clearly labeled time windows; percentiles over a few hundred requests cannot validate tight SLOs.
- As error rates climb, successful throughput can drop even while attempts remain high. Report both.

## 4. Designing a Fair Benchmark

### 4.1. Hold Everything Constant Except the Transport

In an NIO–epoll or NIO–kqueue comparison, keep identical OS/kernel, host/instance type, CPU architecture, container image, CPU quota/affinity, JVM heap/direct memory, JDK, Netty version, network topology, socket options, and load generator.

Inside the application, keep identical `boss`/`worker EventLoop` counts, pipeline, handlers, codecs, allocator, `TCP_NODELAY`, socket buffers/backlog, `WriteBufferWaterMark`, flush policy, blocking-offload mechanism, and TLS settings. Use identical datasets, cache states, and backend dependencies.

**Split testing into two phases:** first fix every parameter to measure the pure transport effect; afterward, if tuning is needed, tune each candidate individually and explicitly report every changed setting. Comparing NIO with 4 workers against epoll with 16 workers cannot isolate the transport's contribution.

### 4.2. Repeatable Run Procedure

1. **Snapshot the environment:** record OS/kernel, JDK, Netty, native artifacts, cores/quota, memory, worker counts, socket options, actual running transport, and app commit/version. Verify no abnormal background workload is running.
2. **Preflight the load path:** verify the generator sustains target rates without dropping connections or saturating network bandwidth. Ensure responses are validated for correctness rather than counting write completions.
3. **Warm-up:** establish connections and warm class loading, JIT, codecs, and relevant caches; exclude startup metrics from main statistics.
4. **Sweep multiple load levels:** test below target, at target, and ramping near saturation. Hold each level long enough to stabilize, e.g., 3–5 minutes if workload allows.
5. **Interleave repeated trials:** run multiple independent trials per transport, alternating order between runs to mitigate cache, thermal, background load, or network drift.
6. **Save raw data and variance:** compare multi-run medians and dispersion; verify errors, p99, memory, CPU, and backpressure before ranking.

Each data row represents **one run**. You can use a CSV schema like:

~~~text
run_id,os_kernel,jdk,netty_version,transport,io_threads,
connections,payload_bytes,offered_rps,completed_rps,
p99_ms,p999_ms,error_pct,cpu_cores,direct_mem_mb,
gc_pause_ms,retransmits,pending_outbound_bytes
~~~

If one transport differs from the other by 1–2% while run-to-run variance is 5%, the data does not prove superiority. Never strip failed/timed-out runs from statistics to make the p99 curve look prettier.

### 4.3. Example Data Analysis (Hypothetical)

Suppose criteria at **40,000 requests/s** offered load are p99 under 25 ms, errors under 0.1%, and CPU under 75% of quota. The table below uses **hypothetical numbers to illustrate decision-making**, not real Netty benchmark numbers:

| Transport on Same Linux Host | Completed req/s | p99 | Errors | CPU/Quota |
|---|---:|---:|---:|---:|
| NIO | 39,900 | 28 ms | 0.05% | 78% |
| epoll | 39,960 | 21 ms | 0.03% | 70% |

If repeated runs confirm this gap, epoll meets both latency and CPU criteria whereas NIO does not. Still check p99.9, variance, memory, and overload behavior. If both meet the SLO and differences lie within measurement noise, NIO's portability and simplicity may be a sensible reason to choose it.

Never conclude from this table that epoll always beats NIO by 7 ms on other systems; these figures exist solely for practicing data interpretation.

## 5. When Results Look Strange: Find the Cause Before Switching Transport

### High p99 While Server CPU Is Low

Inspect load generator queues, network RTT, lock contention, GC pauses, backend dependencies, flush timing, and handlers blocking the `EventLoop`. Low CPU does not mean the pipeline is unblocked; a single serialization point or thread waiting on synchronous I/O still piles up requests.

### Throughput Does Not Increase After Switching to Native

Check CPU quota, TLS encryption, NIC limits, serialized handlers, databases, connection pools, and network retransmissions. When most time is spent in business logic or on the wire, optimizing I/O dispatch may be too small to notice.

### epoll/kqueue Unavailable in Container

Inspect `unavailabilityCause()` and verify Netty/native versions, OS/architecture, artifact/classifier, runtime image, and container restrictions. Do not blame the kernel immediately: a frequent cause is missing or incompatible native libraries. That benchmark run is invalid; record the error rather than silently measuring NIO.

### Direct Memory or Pending Outbound Bytes Grow Continuously

Audit `ByteBuf` ownership and whether `release()` runs on time. Handlers with broken reference counting, use-after-release, or ignoring `Channel.isWritable()` can look fast initially before exhausting direct memory. Monitor watermarks and app queue sizes; throttle inbound reads or slow producers when backpressure triggers.

### NIO and Native Results Flip Between Runs

Verify the actual running transport, environment logs, CPU throttling, background workloads, retransmissions, warm-up, and GC activity. Interleave runs and compare medians/variance instead of cherry-picking favorable runs. If the difference is smaller than measurement noise, record the result as **indistinguishable**.

## 6. Production Rollout Decision and Verification

A transport selection decision requires evidence across these areas:

| Question | Evidence to Archive |
|---|---|
| Does it run properly on the target platform? | OS/kernel, architecture, JDK/Netty, native dependencies, `isAvailable()` result |
| Is the workload representative? | Connections, payloads, request rate, TLS, read/write ratio, connection churn |
| Does it meet SLOs? | p99/p99.9, completed ops/s, errors/timeouts at target and near saturation |
| Does it save resources? | Allocated CPU/cores, direct memory, GC, pending bytes, network utilization |
| Is the difference reliable? | Repeat counts, dispersion, raw data, config, and reproducible scripts |
| Is it operable and reversible? | Actual transport logged/metered, canary, NIO fallback, and native failure alerts |

Once chosen, test in a production-equivalent environment, verify native startup, canary a fraction of traffic, and compare p99, errors, CPU, and memory against baseline. Ramp traffic only when live results align with benchmarks. After major changes to kernel, OS, CPU quota, Netty/JDK, TLS, or load profiles, re-run decision scenarios.

In cross-platform deployments, a practical setup is keeping NIO as the baseline and enabling epoll on Linux or kqueue on compatible platforms once benefits are proven. Fallbacks are only safe when tested and explicitly observed: metrics must report the **loaded transport**, not just the CLI argument requested.

## 7. Mistakes That Skew Conclusions

- Comparing epoll on Linux against kqueue or NIO on a different OS/hardware and attributing differences to transport.
- Changing transport, worker count, codecs, socket buffers, or TLS simultaneously so causes cannot be isolated.
- Using peak throughput or mean latency alone without measuring p99/p99.9, timeouts, retries, and overload.
- Letting the load generator, network, or downstream saturate before the server undetected.
- Measuring closed-loop and ignoring coordinated omission, making tail latency look lower than reality.
- Using non-TLS numbers for TLS services or forgetting connection churn/handshakes.
- Assuming epoll/kqueue classes on the classpath guarantee the native library loaded in the container image.
- Measuring host-wide CPU while the container is quota-limited and missing throttling.
- Ignoring EventLoop-blocking handlers, `ByteBuf` leaks, and backpressure mechanisms.
- Treating a single run's gap as a permanent law regardless of version or workload shifts.

## 8. Practice Exercise: Selecting for a Netty Gateway

**Requirements:** A TCP gateway deployed on Linux with TLS, holding 10,000 concurrent connections with 512 B messages, must achieve **25,000 responses/s**, **p99 under 20 ms**, timeouts under 0.1%, and CPU under 80% of quota.

1. Prepare identical image/JDK/Netty/pipeline/TLS, selecting NIO and epoll configs with identical `EventLoop` counts and socket options.
2. At startup, log the actual active transport and verify `Epoll.isAvailable()`. If epoll is unavailable, record the cause; do not substitute an NIO fallback for that run.
3. Run the load generator from a separate host; step through 10k, 20k, 25k, and 30k offered requests/s with identical connections and message distributions.
4. Warm up, measure steady state, and interleave multiple NIO/epoll trials; record each run as a CSV row per Section 4.
5. Plot completed ops/s, p99, and CPU against offered load; mark where timeouts/backpressure rise and where SLOs break.
6. Write a brief decision stating which transport meets SLOs, result confidence, native operational risks, and rollback plan to NIO.

**Self-assessment:** Did you control variables? Separate offered load from successful throughput? Verify the generator did not bottleneck? Monitor tail latency and errors past saturation? Repeat enough to separate signal from noise? If not, the right conclusion is **more data is needed**, not guessing by gut feel.

## 9. References

- Netty API Javadoc: `io.netty.channel.nio.NioEventLoopGroup`, `io.netty.channel.epoll.Epoll`, `io.netty.channel.kqueue.KQueue`, `ServerBootstrap`, and `SocketChannel` implementations.
- Netty documentation on **native transports**, OS-specific artifacts/classifiers, and **`ByteBuf` reference counting**.
- Java NIO `java.nio.channels.Selector`; OS documentation on **epoll** (Linux) and **kqueue** (BSD/macOS).
- Literature on tail-latency benchmarking, **coordinated omission**, and independent-arrival-rate load testing.

## Key Takeaways

**Choose transports via measurements on the deployment environment.** NIO is a portable multi-OS baseline; epoll/kqueue are native candidates that may pay off under specific load patterns. Accept native complexity only when repeated measurements prove meaningful SLO or cost gains while errors, backpressure, and operability stay under control.
