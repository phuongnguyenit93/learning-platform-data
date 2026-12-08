# Controlled Load Testing and Configuration Comparison

A load test is only useful when it answers a specific question. With Netty, that question might be: does increasing the number of `EventLoop` threads help meet the latency target at the same load; does enabling `TCP_NODELAY` improve small-response latency under the network conditions being tested; or does changing write thresholds reduce queued outbound bytes while maintaining required throughput?

Simply running two configurations twice and comparing requests per second is not enough. JIT compilation, GC, connection count, load generator behavior, network latency, and error accounting can all skew results. This practice builds a repeatable measurement workflow for asynchronous Netty clients/servers, from defining the workload to drawing data-backed conclusions.

## 1. Objectives and Scope

After this lesson, you should be able to:

- Define incoming load and success criteria before running tests.
- Keep the workload constant while varying a single Netty configuration parameter.
- Measure throughput, latency distribution, errors, and resource consumption together.
- Detect when the load generator, queues, or measurement methodology distort results.
- Interpret results within the tested scope and record enough metadata to reproduce runs.

The main experiment uses TCP with length-prefixed messages where the server echoes the exact payload back. This is a minimal workload for observing transport, `Channel`, pipeline, codec, `ByteBuf`, and event loops. It does not fully represent HTTP, database queries, business processing, or UDP.

For real applications, replace the echo logic with the target execution path while keeping the measurement methodology. Never extrapolate echo results directly to predict capacity for an API involving JSON serialization, TLS, and external service calls.

> The goal is finding a configuration that satisfies requirements under stated conditions. One setting is not automatically superior across all hardware, payloads, and connection patterns.

## 2. Formulating a Hypothesis Before Changing Settings

A good hypothesis specifies the independent variable, applied load, and evaluation criteria.

Example:

> With 128 persistent TCP connections, 256-byte application payloads, and a target load of 20,000 requests/second, increasing worker event loops from 4 to 8 lowers p99 latency from scheduled send time to full response receipt, while on-time completion stays at least 99.9% and direct memory stays within budget.

These numbers are illustrative goals; replace them with your system requirements. Before running, lock down:

| Element | What to Define |
|---|---|
| Independent variable | For instance, worker event loop count: 4 or 8 |
| Controlled variables | JDK, Netty, hardware, payload, connection count, TLS, codec, allocator, flush policy |
| Applied load | Target rate, arrival model, size distribution, and concurrency cap |
| Success criterion | Accurate response content, complete frame, before deadline |
| Primary metric | E.g., p99 latency measured from scheduled send time |
| Constraints | Success rate, CPU, memory, connection count, and queue limits |
| Stop rules | Resource limit exceeded, excessive timeouts, or load generator saturation |

Never change the winning criteria after looking at the numbers. If a new interesting metric appears, record it as a hypothesis for the next experiment round.

## 3. Defining Measured System Boundaries

A request passes through several stages before the application receives a response:

```mermaid
flowchart LR
    S[Send schedule] --> Q[Client-side queue]
    Q --> C[Netty client]
    C --> N[Socket and network]
    N --> D[Server-side codec]
    D --> H[Business handler]
    H --> O[Write queue and flush]
    O --> R[Client receives complete frame]
    R --> M[Validate and record metrics]
```

Measuring at different boundaries answers different questions:

- Handler runtime primarily reflects execution inside the handler itself.
- Time from submitting a request to the client pipeline until full response receipt includes more transport overhead.
- Time from when the request was scheduled to be sent also captures queuing delay inside the load generator.

For end-to-end tests, the primary metric should originate from the client with a consistent definition. A fast handler does not prove low user-facing latency if most time is spent sitting in write queues.

Running client and server on the same machine works well for learning loops and quick functional checks. However, CPU, cache, memory bandwidth, and OS scheduler are shared; loopback does not represent a physical network between two hosts.

When drawing conclusions about networked serving capacity, use separate load-generator hosts and document the topology. Never compare A over loopback against B over a network and attribute the difference to Netty.

If running in containers, record CPU quotas, memory limits, and CPU throttling. Visible CPU counts or configured thread counts do not guarantee the process receives full physical CPU budget.

## 4. Designing a Repeatable Workload

### 4.1. Message Unit

TCP is a byte stream and does not preserve individual `write` boundaries. Use identical framing on both sides and mark completion only after the decoder receives a full response.

In this lesson, each frame consists of:

```text
[length: 4 bytes, big-endian][payload: length bytes]
```

The four length bytes are not part of the application payload size. When reporting byte throughput, clarify whether you count payload bytes, frame bytes, or wire network traffic. NIC traffic also includes TCP/IP and lower-layer overhead.

Include a `requestId`, sequence number, and deterministic payload inside the payload. When a connection allows multiple in-flight requests, the client must pair each response with its matching request. Never treat each received `ByteBuf` as one complete response.

### 4.2. Dimensions to Hold Constant

| Workload Dimension | Example to Record |
|---|---|
| Payload | Fixed 256 bytes; or a specific size distribution with ratios |
| Connections | 128 persistent connections established before the measurement phase |
| Concurrency | Maximum 16 in-flight requests per connection |
| Rate | Scheduled target 20,000 requests/second across all clients |
| Ordering | How requests distribute across connections and how responses pair |
| Data | Fixed content or seed and data-generation algorithm |
| Timeout | Deadline and clock start point for the deadline |
| Reconnect | Enabled or not; limits and wait time between attempts |
| Flush | Per request, batched, or on a fixed schedule |
| TLS | Enabled or not, parameters, and session setup policy |

Never increase connection counts between A and B to compensate for a slower configuration. That constitutes a new workload and must be reported separately.

### 4.3. Separating Test Categories

1. **Persistent connections:** measure steady state after connections are established.
2. **Connection churn:** measure setup rate, connect errors, accept cost, and handshakes if applicable.
3. **Slow clients or overload:** measure how the server bounds queues, reacts to slow readers, and recovers.

Mixing scenarios into a single requests/second figure obscures root causes. TLS benchmarks with and without handshakes inside the measurement window are two distinct experiments.

## 5. Open-Loop, Closed-Loop, and Actual Applied Load

### Closed-Loop

A closed-loop client sends a new request after the previous one completes, or maintains a fixed number of in-flight requests. When the server slows down, the send rate automatically drops.

This model is useful for probing concurrency or capacity at fixed in-flight counts. However, it does not hold arrival rate independent of service speed.

In steady state, Little's Law relates average requests in the system, completion throughput, and average residence time:

```text
L = λ × W
```

If an average of 100 requests are in flight with a 10 ms average residence time, throughput is approximately 10,000 requests/second. This is a steady-state average relationship, not a formula for deriving p99 or predicting behavior while queues grow continuously.

### Open-Loop

An open-loop client schedules requests at a chosen arrival rate, largely independent of when previous requests finish. It fits when asking how the system reacts to a given offered arrival load.

Distinguish between:

- Scheduled requests per the arrival schedule.
- Requests actually admitted for sending.
- Requests completed accurately before the deadline.
- Requests dropped at the client, rejected, or expired.

When hitting the in-flight request limit, the client needs an explicit policy: reject sending further requests and count them, or put them in a bounded queue while measuring wait time. Never silently drop requests and report metrics only over successfully sent ones.

### Coordinated Omission

This bias occurs when the load generator skips sends that should have happened while the system stalled. For example, a client sends one request and waits; the server stalls for 500 ms; the client logs a single slow request without modeling the requests that should have arrived during those 500 ms.

To reduce this bias:

- Choose a load model matching the arrival behavior you intend to simulate.
- Record both scheduled send time and actual submit time.
- Measure from scheduled send time when evaluating the impact of falling behind schedule.
- Report un-sent/dropped requests rather than hiding them from the denominator.

Some tools apply histogram correction for certain sampling patterns. Those adjustments rely on specific assumptions; they do not replace reporting send schedules, backlogs, and omitted requests.

## 6. Minimal Netty Server as a Test Baseline

The example assumes the project already has a Netty 4.1 dependency compatible with the JDK. The goal is holding the TCP processing path fixed: decode frame, echo payload, and re-frame. Two system properties illustrate configuring workers and `TCP_NODELAY`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class ControlledEchoServer {
    private static final int MAX_PAYLOAD = 64 * 1024;

    public static void main(String[] args) throws Exception {
        int port = Integer.getInteger("bench.port", 9000);
        int workers = Integer.getInteger("bench.workers", 4);
        boolean noDelay = Boolean.parseBoolean(
                System.getProperty("bench.tcpNoDelay", "true"));
        if (workers < 1) {
            throw new IllegalArgumentException("bench.workers must be positive");
        }

        EventLoopGroup acceptors = new NioEventLoopGroup(1);
        EventLoopGroup ioWorkers = new NioEventLoopGroup(workers);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(acceptors, ioWorkers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.TCP_NODELAY, noDelay)
                    .childOption(ChannelOption.ALLOCATOR,
                            PooledByteBufAllocator.DEFAULT)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            channel.pipeline().addLast(
                                    "frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            MAX_PAYLOAD + 4, 0, 4, 0, 4));
                            channel.pipeline().addLast(
                                    "frameEncoder", new LengthFieldPrepender(4));
                            channel.pipeline().addLast(
                                    "echo",
                                    new SimpleChannelInboundHandler<ByteBuf>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx,
                                                ByteBuf payload) {
                                            ctx.writeAndFlush(
                                                    payload.retainedDuplicate())
                                                    .addListener(
                                                        ChannelFutureListener
                                                            .CLOSE_ON_FAILURE);
                                        }

                                        @Override
                                        public void exceptionCaught(
                                                ChannelHandlerContext ctx,
                                                Throwable cause) {
                                            ctx.close();
                                        }
                                    });
                        }
                    });

            Channel server = bootstrap.bind(port).sync().channel();
            System.out.printf("port=%d workers=%d tcpNoDelay=%s%n",
                    port, workers, noDelay);
            server.closeFuture().sync();
        } finally {
            ioWorkers.shutdownGracefully().syncUninterruptibly();
            acceptors.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

The `.sync()` calls sit on the `main` thread, not inside event loop callbacks. Never put synchronous waits, sleep, slow file writes, or blocking service calls inside `channelRead0`.

`SimpleChannelInboundHandler<ByteBuf>` automatically releases the message after the callback. `retainedDuplicate()` keeps an extra reference for the asynchronous write path; the outbound pipeline manages the lifecycle of the dispatched reference. Writing `payload` directly and letting the callback auto-release can corrupt buffer ownership before the write completes. Do not add an extra `release()` for a buffer whose ownership was handed over to the pipeline.

Write future success describes the write outcome on the local Netty side. It does not prove the remote application read, validated, or processed the response. Measurement completion still belongs on the client after receiving and validating the complete frame.

The example uses a fixed flush policy. Never assume `writeAndFlush` per request is always optimal. If evaluating batching, make it a dedicated test variable and document when flushes occur.

This server does not yet implement full protection against slow-reading clients. Watermarks are signals, not hard bounds on all queued outbound memory. Before running slow-reader or overload scenarios, add application-level backpressure and corresponding limits.

## 7. Configurations Worth Investigating

### Worker Event Loop Count

One `EventLoop` can serve multiple `Channel`s. Adding workers does not mean a single connection runs concurrently across multiple event loops, nor does it make a blocking handler safe.

More threads can leverage spare CPU capacity, yet can also increase contention, context switching, and resource pressure. Pick candidate values grounded in real CPU/quotas and measure; never assume doubling threads doubles throughput.

Keep connection counts constant so channel distribution across event loops does not become an unintended variable. With only a single connection, adding workers generally does not make that channel's processing span multiple threads.

### `TCP_NODELAY`

This option governs TCP's coalescing of small writes. Its impact depends on write size, request/response patterns, flush timing, RTT, and the TCP stack.

Compare under identical payloads and flush policies. Record both latency and byte/packet counts when analyzing network cost. Never infer from loopback echo that the setting produces the same effect across a real network.

### Allocator and `ByteBuf`

Comparing allocators requires holding payload, codec, and connection count constant. Measure allocation rate, GC, direct memory, and RSS together rather than heap alone.

Pools retain memory for reuse; memory not immediately returned to the OS does not prove a leak. Conversely, flat heap does not prove direct memory is not climbing. Track trends and correlate with connection state, load level, and buffer management.

Leak detection settings, log levels, and profiling tools must match between A and B. Aggressive leak checks are great for diagnostics, but their overhead must stay separate from representative performance runs.

### Watermarks and Backpressure

`WRITE_BUFFER_WATER_MARK` toggles a channel's writable state as pending writes cross thresholds. It is not a hard cap rejecting further writes.

Applications must observe `channelWritabilityChanged`, bound queues, and decide to defer, throttle, or reject work. Changing watermarks while producers keep writing unbounded merely fires the signal earlier without solving memory accumulation.

`AUTO_READ` controls automatic inbound reading. It does not directly limit outbound buffers. In some backpressure designs, inbound reads can be paused when outbound writes back up, provided you handle re-enabling, cap in-flight messages, and guard against protocol deadlocks.

### TLS and Transport

When testing TLS, hold provider, protocol version, cipher, certificates, and session reuse policy constant. Evaluate handshake cost separately from established-connection transfer cost.

Switching from NIO to a native transport is its own test variable requiring compatible OS, libraries, and settings. Never change transport, TLS provider, and workers simultaneously and attribute the entire difference to a single knob.

## 8. Designing Client-Side Latency Measurement and Counters

Do not subtract wall-clock timestamps inside a JVM. Use a monotonic clock such as `System.nanoTime()` to measure intervals. Never subtract `nanoTime()` values across two JVMs or two machines; they do not share a reference epoch.

A request tracking record can include:

```text
requestId
scheduledAtNanos     // client-side scheduled send time
submittedAtNanos     // time client actually submitted request to send path
deadlineNanos
completedAtNanos     // after receiving complete response and validating it
state                // pending, success, timeout, rejected, failed
```

This separates:

```text
pre-send wait        = submittedAtNanos - scheduledAtNanos
send-to-complete     = completedAtNanos - submittedAtNanos
scheduled latency    = completedAtNanos - scheduledAtNanos
```

Pick the primary metric and keep it consistent across configurations. If deadlines start from scheduled send time, requests delayed too long on the client can expire before actually being sent; classify that failure type accurately.

### Avoiding Double Counting

Timeouts and responses can arrive very close together. Each request may transition into only one terminal state. If all updates happen on the channel's event loop, keep that rule consistent; if updating from multiple threads, use proper synchronization.

Responses arriving after timeout must be counted as late responses and have their buffers properly released. Never add them back into successes, and never leave requests dangling in tracking maps indefinitely.

At the end of the load phase, wait a bounded drain window to classify remaining in-flight requests against their deadlines. Report the load phase duration and drain duration separately; never stretch the throughput denominator just to make numbers look cleaner.

You can report both success counts for requests emitted during the measurement window (after drain) and time-bucketed completion throughput. These two metrics have different boundaries; name them clearly and never mix warm-up completions into the measurement window.

### Histograms and Percentiles

Report at least p50, p95, p99, and sample count; add p99.9 when sample counts are large enough for the tail to be meaningful. Maximum values aid investigation but are too unstable to serve as standalone criteria.

Never average p99 values across multiple clients and call that the system-wide p99. To obtain a combined distribution, merge compatible histograms or aggregate samples properly. Histograms must share the same units, precision, and value range; never silently clip out-of-range samples.

A histogram covering only successful requests hides timed-out requests. When reporting such percentiles, state the sample population explicitly and pair it with the timeout rate. Lower p99 alongside rising timeouts can simply reflect dropping slow tail samples from the success set.

## 9. Minimum Metric Suite

| Group | Metrics and Rationale |
|---|---|
| Load | Target rate, actual emitted rate, requests dropped or rejected at client |
| Outcomes | On-time successes, timeouts, invalid responses, connection errors, late responses |
| Throughput | On-time requests/second, payload bytes/second, and measurement duration |
| Latency | Histogram, p50/p95/p99, sample count, explicit start and end definitions |
| CPU | Client/server CPU, quota, throttling, per-thread utilization if available |
| Memory | Heap, direct buffer/allocator per active tool, RSS, GC, and allocations |
| Event loop | Task execution lag, pending tasks when observable |
| Write path | Unwritable transitions and duration, pending outbound bytes per measurement setup |
| Network | Bandwidth, packets, retransmissions, socket or NIC errors |
| Connections | Open connections, new connects, abnormal closes, and reconnects |

Metric names and availability depend on tooling, version, and transport. Never label a metric "system-wide pending outbound bytes" if it actually reads only a single channel's counter.

### Measuring Event Loop Lag

You can schedule a lightweight periodic task and measure the delta between its scheduled time and actual execution time. This metric highlights event loop stalls, though it is also influenced by GC, OS scheduling, and CPU saturation.

Measurement tasks must be short and avoid synchronous logging. Keep the same observation interval across runs. Avoid scheduling heavy per-request timers just to measure the event loop if doing so noticeably alters the workload.

### Checking the Load Generator

If the client hits its CPU limit, falls behind its send schedule, or saturates its network before the server does, results may simply describe client bottlenecks. Resolve client bottlenecks before concluding the server cannot handle the target load.

Never scale up the load generator solely for the configuration you want to win. Any change to client capacity must apply to all compared configurations in a fresh test round.

## 10. Step-by-Step Run Procedure

### Step 1: Lock Down Configuration and Versions

Record application version or commit hash, JDK, Netty, OS/kernel, transport, JVM flags, heap/direct memory limits, CPU/quotas, and network setup. Record effective applied values, not just intended parameters.

For key socket options, read back effective values when APIs allow. For workers, record the exact values passed to group constructors. Keep logging config, metric exporters, and sampling identical across runs.

### Step 2: Functional Smoke Test at Low Load

Verify framing, payloads, request IDs, timeouts, disconnect handling, and buffer lifecycles before ramping up load. `EmbeddedChannel` is useful for testing codecs and handlers without real sockets.

However, `EmbeddedChannel` does not measure TCP, kernel, NIC overhead, or real event loop work distribution. Functional tests do not substitute for end-to-end benchmarks.

### Step 3: Startup and Warm-Up

Start server and client following the same procedure. Establish connections, send warm-up traffic, and exclude warm-up data from measurement phase reports.

Warm-up brings JIT, class loading, pools, and initial data structures to a representative state. Do not pick durations by gut feel; verify that throughput, latency, and resource usage have stabilized. If stabilization times differ across configs, document the rule for starting the measurement phase.

### Step 4: Measure at Target Load

Starting with 30 seconds warm-up and 120 seconds measurement is a practical baseline for this exercise. That is not a statistical guarantee; real workloads may need longer windows to capture GC, periodic events, or tail latency.

Mark clear start/end boundaries on both client and server metrics. Collect sub-intervals to reveal time trends rather than a single aggregate number that hides degradation phases.

### Step 5: Drain, Classify, and Validate

Stop scheduled emissions, resolve remaining pending requests per agreed rules, and reconcile counters. Simple accounting model at the end of a run:

```text
scheduled requests
    = admitted requests + client-rejected/dropped requests

admitted requests
    = successes + timeouts + other failures + unclassified requests
```

Terminal buckets must be mutually exclusive. After drain and final classification, unclassified requests should equal 0; if non-zero, explain why. Late responses are an extra counter tied to timed-out requests, not a new terminal bucket added onto total requests.

If the client fell behind schedule, config was wrong, or metrics went missing, mark the run invalid according to pre-defined criteria. Never silently delete an invalid run; retain the data and rejection reason for review.

### Step 6: Restart and Repeat Under Control

Repeat using independent process runs to observe run-to-run variance. Start with at least a few runs per configuration; increase run counts if differences are close to noise or higher confidence is needed.

Alternate run order deterministically or randomize with a seed. Always running A cold and B hot turns run order into a confounding variable. If suspecting residual effects such as pools, connections, or OS state, apply identical reset rules and stabilization times to every run.

## 11. Test Matrix: Varying One Factor Per Round

A worker investigation round can be structured as follows:

| Config | Workers | Connections | Payload | Flush | TLS |
|---|---:|---:|---:|---|---|
| A | 4 | 128 | 256 bytes | Per request | Off |
| B | 8 | 128 | 256 bytes | Per request | Off |

Run each configuration across the same offered load levels, e.g., 5,000, 10,000, 15,000, and 20,000 requests/second. Pick levels after initial exploration to span light load, near-saturation, and target operating conditions.

Compare A and B at the **same offered load** before comparing peak throughput. A configuration with higher peak throughput can still violate p99 targets at operating load.

Never capture just a single "max throughput" point. Plot offered load against p99, success rate, and resource usage to locate where queues begin accumulating.

After selecting an appropriate worker count, open separate rounds for `TCP_NODELAY` or batching. If suspecting interaction between two factors, run a full matrix of relevant combinations. Conclusions then apply to the measured combination rather than attributing all effects to a single setting.

### Signs of Approaching or Exceeding Capacity

- Completed throughput grows slower than offered load.
- Latency, pending request counts, or unwritable durations climb over time.
- Timeouts begin appearing and drain phases stretch out.
- CPU/quotas, network, or other resources approach saturation.
- Resources fail to return to steady state after load drops.

Low CPU does not guarantee ample headroom: a single event loop, lock, NIC, or external dependency can be the bottleneck. Nor does high CPU prove you found the primary bottleneck; correlate all signals.

## 12. Reading Results Without Cherry-Picking

The table below contains **synthetic data for practicing analysis**, not measured benchmarks and not a recommended Netty worker count. All runs target 20,000 requests/second; p99 is measured from scheduled send time across successful responses.

| Run | Config | p99 | On-Time Completion vs Scheduled | Avg Server CPU |
|---|---|---:|---:|---:|
| 1 | A, 4 workers | 8.8 ms | 99.98% | 64% |
| 2 | B, 8 workers | 6.4 ms | 99.98% | 79% |
| 3 | B, 8 workers | 6.7 ms | 99.97% | 80% |
| 4 | A, 4 workers | 9.0 ms | 99.98% | 65% |
| 5 | A, 4 workers | 8.6 ms | 99.97% | 64% |
| 6 | B, 8 workers | 6.5 ms | 99.98% | 79% |

From these columns alone, we can say B achieved lower p99 in the synthetic runs at higher CPU cost. We cannot yet confirm B satisfies all criteria because memory usage, client validation checks, error breakdowns, and other load tiers are missing.

Document CPU normalization. "80% of an 8-CPU host" differs from "80% of a single CPU." Without a consistent calculation method, CPU tables cannot be reliably compared.

A solid conclusion reads like:

> In environment E, under workload W and load level R, configuration B met the target latency and completion rate criteria at higher CPU cost than A. Repeated runs show a consistent directional difference. Conclusions do not yet cover connection setup load, TLS, or large payloads.

If the gap between configs is close to or smaller than run-to-run variance, the proper conclusion is insufficient evidence to distinguish them. Never compare B's fastest run against A's slowest run.

When computing confidence intervals or statistical tests, select methods suited for time-correlated data. Millions of requests inside one process do not automatically equal millions of independent observations of the difference between two configs.

## 13. Common Experimental Mistakes

| Practice | Why It Misleads | Fix |
|---|---|---|
| Reporting only requests/second | Throughput can look high by tolerating huge tail latency or errors | Pair with histograms, completion rate, and offered load |
| Logging every request | Log I/O and formatting distort the hot path | Use counters, histograms, and steady sampling |
| Changing workers, allocator, and payload together | Cannot isolate what caused the difference | Split rounds or design a proper factorial matrix |
| Counting each `channelRead` as a request | TCP can split or merge data | Count complete decoded frames |
| Treating write future as completion | Does not prove remote peer received or processed it | Measure after client validates the response |
| Watching heap only | Direct buffers or native memory may grow | Collect direct memory, RSS, and allocator metrics |
| Excluding timeouts from all reports | Histograms look artificially clean when slow calls drop out | Report timeouts and state percentile population |
| Setting watermarks then writing unbounded | Watermarks only emit a signal | Enforce limits and react to backpressure |
| Co-locating client without monitoring client | Resource contention misattributes root cause | Monitor both sides; separate hosts when needed |
| Running only once after startup | Mixes warm-up effects with environment noise | Warm up and repeat independent processes |
| Enlarging queues to reduce rejections | Converts fail-fast errors into long waits and higher memory | Keep bounds; measure queue wait time and deadlines |
| Heavy profiling on only one config | Observer overhead becomes a confounding variable | Separate diagnostic runs or apply identically |

Microbenchmarks such as JMH help evaluate a single codec or small JVM algorithm. They do not replace real socket client/server tests. Distinguish "how much does one encode cost" from "what p99 can the system sustain under a given arrival rate."

## 14. Adapting for UDP

When switching to UDP, redesign the unit of work and success criteria. Datagrams do not provide delivery, ordering, or deduplication guarantees to the application.

Attach sequence/request IDs and track sent, received, duplicate, out-of-order, and lost datagrams. When responses exist, record timeouts and request/response pairing. Never treat successful local `send` calls as requests successfully processed by the server.

Keep datagram sizes and network path properties constant. Sizes interact with MTU and fragmentation, strongly skewing results; never mix those changes with worker changes. TCP metrics like TCP retransmissions do not apply directly to UDP.

For both TCP and UDP, testing under controlled latency, bandwidth caps, or packet loss should be separate scenarios. Save network emulation settings alongside results and apply them identically to A and B.

## 15. Result Archive and Completion Criteria

An archive should be clear enough for another engineer to reproduce:

```text
experiment-id
  question-and-acceptance-criteria
  environment-and-versions
  application-revision
  effective-client-and-server-config
  workload-and-seed
  run-order-and-reset-policy
  per-run-counters
  latency-histograms
  time-series-metrics
  invalid-runs-and-reasons
  observations-and-decision
```

This is a logical archive layout, not mandatory filenames or storage tools. Keep raw counters and histograms alongside interpretations; dashboard screenshots alone are rarely enough to audit aggregation methods.

This practice is complete when you have:

1. A hypothesis targeting a single Netty setting with predefined success criteria.
2. A workload specifying protocol, framing, payload, connection count, rate, concurrency, and deadline.
3. Two configurations A/B in the same environment with effective settings recorded.
4. Repeated runs with warm-up, measurement phase, drain, and controlled run order.
5. A report covering scheduled load, actual sent load, completion rate, latency histograms, and both client/server resources.
6. A conclusion stating gains, costs, variance, and unmeasured scope.

To extend this, test a slow-reading client with bounded queues, then observe writability, memory, and recovery time. A configuration that is fast under favorable load but accumulates unbounded memory under congestion does not satisfy stable operational requirements.
