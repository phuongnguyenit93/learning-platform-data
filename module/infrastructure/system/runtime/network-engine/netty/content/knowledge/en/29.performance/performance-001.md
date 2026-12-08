# Model the Load Before Choosing Configurations

> **Chapter:** Performance  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP; practicing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel`, and avoiding blocking the event loop.  
> **Focus:** Choose Netty configurations from a **quantitative load model** and **service objectives**, rather than guessing thread counts, buffer sizes, or timeouts based on an echo benchmark that does not represent production.

## 1. Why Model the Load Before Tuning?

The same server may handle 50,000 idle connections yet overload when just 500 concurrent connections send many large requests. A localhost echo benchmark can report very high throughput and still fail to predict production latency when traffic goes through TLS, databases, brokers, and mobile networks. Conversely, increasing `NioEventLoopGroup` from 4 to 32 cannot improve an already saturated database; increasing `WRITE_BUFFER_WATER_MARK` may only buffer more bytes for slow-reading clients.

A well-founded configuration decision must answer three questions:

1. **What load?** How many connections, requests/s, messages/s, payload sizes, burst patterns, connection lifecycles, error rates, TLS handshakes, and downstream speeds?
2. **What quality?** p95/p99 end-to-end latency, success rate, memory/CPU limits, target throughput, post-burst recovery time, and overload behavior?
3. **What evidence?** Reproducible benchmarks, measuring both client and server sides, a sufficiently capable load generator, comparing one change at a time, and testing overload as well.

There is no "fastest Netty configuration" for every application. Netty is an asynchronous I/O framework; the actual bottleneck may lie in the socket, `EventLoop`, codec, allocator, TLS, worker pool, database, or the load generator itself.

**Expected outcomes:** after this lesson, learners can write a *workload contract*, roughly estimate CPU/network/memory/concurrency budgets, translate a workload into Netty configuration hypotheses, and design tests to confirm or refute each hypothesis.

## 2. Metrics That Must Be Defined Separately

### 2.1. Do Not Equate Connections with Requests

| Metric | Unit | Meaning |
| --- | --- | --- |
| `open_connections` | TCP Channels | Total open connections; many connections may be idle |
| `connection_arrival_rate` | Connections/s | Rate of new connection creation, affecting accept, TLS, and auth |
| `offered_load` | Requests/s | Rate the source **wants to send**, even if the server cannot keep up |
| `attempted_load` | Requests/s | Rate the client actually emits, which may be lower than scheduled |
| `admitted_load` | Requests/s | Rate the server accepts into processing |
| `completed_throughput` | Requests/s | Requests completed according to defined criteria |
| `in_flight_requests` | Requests | Sent/accepted but without a final result yet |
| `message_rate` | Frames/s | Number of frames across the protocol; not necessarily equal to requests/s |
| `service_time` | ms | Time a resource spends processing work, excluding all waiting |
| `response_time` | ms | Total time across the measurement boundary, which may include queue/network |

For example, 10,000 Channels each sending one message per minute produce an average of about 167 messages/s. Those same 10,000 Channels sending one message simultaneously within 0.1 seconds create a burst equivalent to 100,000 messages/s in a short window. A single number like "10,000 concurrent clients" cannot express this difference.

Similarly, you cannot claim "handles 3,000 RPS" if the load generator intended to send 3,000 RPS but the server only completed 1,500 RPS while the rest timed out or were rejected.

### 2.2. Distinguishing Types of Latency

A request may pass through: client queue → network → TLS/decode → business queue → CPU/DB/RPC → encode/write buffer → network → response receipt. Measuring end-to-end from the client differs from measuring handler duration alone:

- **End-to-end latency:** from the time the request is scheduled/emitted at the client until the client receives the complete response, under the chosen load model.
- **Server application latency:** from when the message is accepted by the handler until server-side processing finishes.
- **Queue wait:** from when a task enters the queue until a worker starts it.
- **Write-future completion:** Netty has completed or failed the write operation at the transport layer; **this does not prove the peer has read it or business logic has committed**.
- **Downstream latency:** actual time spent in the DB, API, cache, or broker.

Measure the p50/p95/p99 distribution along with timeout/rejection rates. Reporting only the average time of successful requests can hide tail latency. Do not directly sum the p99 of individual layers and call it end-to-end p99: distributions and correlations across layers differ.

An example SLO: "at 3,000 requests/s and 10,000 persistent connections, end-to-end p99 is under 200 ms, at least 99.9% of requests succeed; the system recovers from a burst within 30 seconds." This is a **lesson assumption**, not a universal standard.

### 2.3. Workload Must Include Distributions, Not Just Averages

Do not write `payload = 2 KiB` if in reality 70% of requests are 256 B, 25% are 4 KiB, and 5% are 64 KiB. Large payloads can change `ByteBuf` allocation cost, direct memory, TLS encryption, write buffering, and TCP segmentation.

You also need to know the request mix (read/write/streaming/heartbeat), whether response ordering is required, per-task deadlines, retry rates, requests per Channel, fast/slow client cohorts, and synchronized emission scenarios.

## 3. Workload Contract Table for a Netty Service

| Load Group | Must Declare | Why It Matters |
| --- | --- | --- |
| Long-lived connections | Total Channels, lifetime, idle ratio | FD cost, socket/Channel state, timers |
| New connections | New connections/s, TLS handshakes/s, reconnect burst | Handshake CPU, accept backlog, OS limits |
| Request-response | Offered RPS, mix, payload and response distributions | CPU/codec, queues, bandwidth |
| Streaming | Frames/s, data direction, consumer read rate | Backpressure, outbound pending bytes |
| Write commands | Write ratio, DB commit, idempotency | Downstream bottlenecks and replay |
| Heartbeat | Interval, Channel count, frame size | Scheduler, connection liveness, overhead |
| Peak/burst load | Peak/average factor, duration, and synchronization | Admission, queues, and recovery time |
| Malformed/untrusted load | Oversized frames, parser errors, bad AUTH | Frame limits, CPU, and close time |
| Abnormal network | RTT, jitter, packet loss, slow-reading clients | p99, write backlog, and timeouts |
| Downstream dependencies | Service time, concurrency, timeout, pool size | Actual capacity often lies outside Netty |

At least three scenarios should be built: **steady state**, **planned peak**, and **overload/recovery**. If production uses TLS/mTLS, the benchmark must use real certificate verification configuration; do not substitute plaintext results for TLS.

### 3.1. Hypothetical Workload Example

A server receiving messages from devices:

- 8,000 persistent connections; 80% only send a heartbeat once every 30 seconds.
- 20% active, each device sending 5 frames/s, size 512 B.
- 64 B ACK per frame; 200 connections/s re-established during bad intervals.
- 70% of frames have simple processing, 30% require downstream calls.
- Target peak p99 latency of 150 ms; already-ACKed business commands must not be dropped.

Preliminary average message load: 6,400 idle devices / 30 seconds ≈ 213 heartbeats/s; 1,600 active devices × 5 = 8,000 frames/s. Total at least ≈ 8,213 frames/s under the assumption; if heartbeats from active devices are also emitted separately, they must be added. This is only a starting baseline: burst, response distribution, TLS handshakes, CPU cost, DB-bound command ratio, and retry behavior still need to be added.

### 3.2. Resources Affected by Load Type

```mermaid
flowchart LR
    A["Workload: connections / arrival / payload / mix"] --> B["Transport TCP/UDP + TLS"]
    B --> C["EventLoop + decoder + ByteBuf"]
    C --> D["Business queue + concurrency"]
    D --> E["Database / RPC / storage"]
    E --> F["Response encoding + ChannelOutboundBuffer"]
    F --> G["Client-perceived latency & success"]
```

Increasing the capacity of an earlier layer does not help the whole system if a downstream layer remains the bottleneck. For example, increasing socket-reading threads when the DB is already saturated may only accumulate more requests.

## 4. Load Generation Models: Open-Loop, Closed-Loop, and Coordinated Omission

### 4.1. Closed-Loop: Each Client Waits for a Response Before Sending Next

```text
Client A: send → wait → receive → think → send
Client B: send → wait → receive → think → send
```

The request rate naturally drops when the server slows down because the client must wait. This model may fit interactive users or systems with genuine concurrency limits, but does not represent telemetry sources emitting on an independent clock.

### 4.2. Open-Loop: Scheduled Emission Independent of Responses

```text
t = 0 ms:  send scheduled request 1
t = 1 ms:  send scheduled request 2
t = 2 ms:  send scheduled request 3
... response may arrive late, does not dictate emission schedule.
```

Open-loop uses an arrival rate schedule independent of server latency, suitable when production receives events on a schedule or from many independent sources. The load generator must be strong enough not to fall behind its own schedule; measure scheduled time, actual send time, and schedule lag separately.

### 4.3. Coordinated Omission: Missing Bad Intervals in Measurements

When the server slows down, a closed-loop client stops sending new requests and only records the latency of requests actually emitted. Requests that **would have arrived** under an independent source vanish from the dataset, making p99 look artificially good.

To avoid wrong conclusions:

1. Record all of scheduled, attempted, admitted, completed, failed, and timed out.
2. Define latency from the scheduled timestamp when evaluating open-loop, or report scheduling delay separately.
3. Do not filter timeouts out of the reliability report and call the remainder "the entire workload".
4. Measure CPU, NIC, and queues of the load generator; when the generator overloads, actual offered load no longer matches the target.
5. Keep the load generation model unchanged when comparing configurations; do not mix open-loop and closed-loop results.

**Modeling step conclusion:** If you do not yet know the traffic arrival pattern and what limits cause clients to stop sending, you cannot trust a throughput/latency chart.
## 5. Estimating Budgets Before Increasing Parameters

### 5.1. Little's Law for In-Flight Requests

In steady state, within the same measurement boundary:

\[
L = \lambda W
\]

Where `L` is the average number of requests in the system, `λ` is the average completed throughput, and `W` is the average response time (in seconds).

For example, if `λ = 3,000 requests/s`, `W = 25 ms = 0.025 s`, then:

\[
L = 3000 \times 0.025 = 75
\]

On average there are about 75 in-flight requests within this boundary. **Do not substitute p99 into the formula above to compute "p99 concurrency"**: Little's Law uses averages and appropriate stationarity assumptions. Bursts and tail distributions must be measured separately.

Do not equate `L` with the number of TCP Channels. A Channel can have 0 or many outstanding requests depending on protocol, multiplexing, and per-channel limits.

### 5.2. Preliminary CPU Demand Calculation

If a request requires an average of `0.5 ms` of server CPU, at 3,000 requests/s, the CPU demand is approximately:

\[
3000 \times 0.0005 = 1.5 \ \text{CPU-seconds/second}
\]

That is equivalent to 1.5 logical cores running 100% busy for that CPU portion alone, excluding TLS, GC, kernel, logging, monitoring, and other request types. With a target of not exceeding 60% utilization, this work requires approximately `1.5 / 0.6 = 2.5` logical cores before overhead.

**This is not a formula for choosing the EventLoop count.** When processing involves blocking, CPU may still have idle headroom while tail latency climbs. You need to measure `EventLoop` lag, per-thread CPU, runnable tasks, thread states, and downstream latency to decide.

### 5.3. Calculating Traffic by Direction and Frame Size

With 3,000 requests/s, average 1 KiB request and 4 KiB response:

- Inbound payload ≈ 3,000 KiB/s ≈ **2.93 MiB/s**.
- Outbound payload ≈ 12,000 KiB/s ≈ **11.72 MiB/s**.

This is only application payload, excluding TCP/IP overhead, TLS records, ACKs, retransmissions, keepalives, and framing encoding. Peak/burst sizes can be several times larger than the average; UDP traffic also has datagram/drop overhead different from TCP.

With hundreds of thousands of very small messages per second, *frame/packet rate* overhead can dominate over byte bandwidth. Therefore benchmarks should record requests/s, messages/s, packets/s, and bytes/s when appropriate.

### 5.4. Reasoning About Memory per Channel and per Request

A mental budget:

\[
M_{total} \approx M_{JVM} + N_{conn}M_{conn}
+ N_{inflight}M_{request} + M_{outbound} + M_{TLS}
\]

Depending on measurement tools, groups may overlap; this is a way to enumerate costs, **not an exact sum if groups double-count**. Track heap, direct memory, native allocator, thread stacks, kernel socket memory, and cgroup RSS.

For example, 10,000 Channels with an average of 12 KiB of per-Channel state/buffers already consume about 117 MiB before other components. Take real numbers from profiling and metrics; do not treat 12 KiB as a Netty constant.

For retained `ByteBuf`s and business queues: a queue of 2,000 elements × 64 KiB/frame can hold nearly 125 MiB of payload, excluding active workers, buffers, object graphs, and messages waiting to be written. A queue bounded by **request count** should be paired with a total **byte limit** if payloads have a wide size distribution.

### 5.5. Queue Budget by Deadline, Not "Generous" Values

If the end-to-end p99 target is 200 ms, the application cannot admit a request that may sit in a queue for seconds and still promise to meet the SLO. You must:

1. Measure `queue_wait` and `business_duration` distributions separately.
2. Set deadlines per request type and compute remaining time right at admission.
3. Bound global/per-channel WIP and queue size according to completion capacity, not connection count.
4. Reject early or pause the producer when no capacity remains; do not silently hold requests until they expire.
5. Test tail latency and rejection rate under overload, and check the time it takes the system to return to normal after a burst.

You can use `L_q = \lambda W_q` for the **average** at the queue segment when the system is stable and measurement boundaries are consistent; do not use this formula to derive p99 thresholds.

## 6. Translating Workload into Netty Configuration Hypotheses

Each parameter should be tied to **a bottleneck and a measurement that can falsify the hypothesis**.

| Observed Symptom | Question to Ask Before Tuning | Configuration/Design Group |
| --- | --- | --- |
| High EventLoop CPU, increasing lag | Is there CPU-bound/blocking code in handlers? | Offload business work, consider EventLoop count |
| Idle EventLoop but high p99 | Is DB/RPC slow or is the queue full? | Bounded business pool, downstream timeout/quota |
| Many idle Channels, high memory | How large are per-channel state, TLS, and socket buffers? | Connection lifecycle, timers, buffer budget |
| High TLS handshakes/s | Connection churn or client reconnect storm? | Connection reuse, TLS config, handshake capacity |
| Small frames, high message rate | How much overhead is from decoder/syscall/flush? | Framing, appropriate batching, minimal pipeline |
| Large payloads and growing direct memory | How long are `ByteBuf`s held, are they released properly? | Allocator, copy/retain, byte budget, leak checks |
| Slow-reading client, outbound backing up | Does `isWritable()` drop, do pending bytes grow? | Write buffer watermarks and inbound pause |
| 5x burst makes queue grow indefinitely | Is there an admission limit/deadline? | Global/per-channel WIP, reject policy |
| Many TCP connect errors | Kernel, FD, backlog, or TLS? | `SO_BACKLOG`, connect timeout, socket limits |
| Heavy UDP drops | Kernel receive buffer, packet rate? | Packet sizing, receive budget, drop policy |

### 6.1. EventLoop Count Does Not Correspond to Connection Count

`NioEventLoopGroup` multiplexes many `Channel`s onto a number of event loop threads. Do not create one thread per connection. Thread count needs to account for CPU quota/cgroup, blocking in the pipeline, network syscall load, crypto/codec cost, and channel distribution.

A reasonable experiment plan might be 2, 4, 8 EventLoops on **the same machine and same workload**; these are illustrative comparison points, not default recommendations. Increase only if metrics show the EventLoop is the bottleneck and CPU headroom remains.

**Do not call** `Thread.sleep()`, `Future.get()`, blocking DB/RPC, or `sync()` inside handlers running on an EventLoop. Offload slow work to a bounded worker pool or use asynchronous I/O APIs. Avoid `CallerRunsPolicy` if it can execute blocking tasks directly on the EventLoop when the worker pool is full.

### 6.2. `ByteBuf`, Codecs, and Batching

- `LineBasedFrameDecoder(maxLength)` or `LengthFieldBasedFrameDecoder(maxFrameLength, ...)` must have limits; do not remove validation just to get higher throughput.
- Workloads with many small frames differ greatly from workloads with few large frames: small frames are sensitive to callback/flush overhead; large frames are sensitive to copying, direct-memory retention, and bandwidth.
- Copying data into a small DTO is sometimes safer and easier to control than passing a `ByteBuf` through queues. `retainedDuplicate()` avoids copying but must have a clear release owner across success/reject/cancel paths.
- Calling `writeAndFlush()` for every single message can incur many flushes; sensible batching helps throughput but increases wait time and must respect deadlines.
- TLS/mTLS changes CPU, handshake latency, buffering, and memory; **do not use plaintext benchmarks to infer production TLS performance**.

### 6.3. `autoRead` and `isWritable` Do Not Replace Admission Control

`Channel.isWritable()` reflects the outbound write buffer and writability flags; it does not tell you whether the database can accept more requests. `channel.config().setAutoRead(false)` reduces subsequent read attempts, but does not cancel already-decoded frames or tasks already queued. Combine:

```text
Global WIP <= global admission limit
Per-Channel WIP <= per-Channel hard limit
Business queued <= bounded queue capacity
Business running <= worker/downstream concurrency cap
Outbound pending bytes <= backpressure policy
Frame length <= protocol maximum
Each request <= deadline / resource budget
```

When limits are exceeded, define whether to return an error, pause, or close the connection per protocol. Do not create unbounded queues to "avoid errors," because that typically turns fast failures into slow timeouts and memory pressure.

### 6.4. Frequently Misunderstood Transport Parameters

| Option | Primary Effect | Must Not Assume That |
| --- | --- | --- |
| `SO_BACKLOG` | TCP listen backlog hint, still OS-dependent | Increasing backlog increases business throughput |
| `TCP_NODELAY` | Affects Nagle's algorithm | Enabling it is always better for every workload |
| `SO_KEEPALIVE` | Kernel TCP keepalive | It replaces application heartbeats or request timeouts |
| `SO_RCVBUF`/`SO_SNDBUF` | Socket buffers, influenced by OS | Larger values always reduce tail latency |
| `CONNECT_TIMEOUT_MILLIS` | TCP connect timeout | It also bounds TLS handshake and app auth |
| `WRITE_BUFFER_WATER_MARK` | Low/high thresholds for outbound writability state | It bounds the business queue or total process memory |

For TLS, set a separate handshake timeout and verify certificate chain/hostname according to policy; do not use trust-all just to "get a nice benchmark."

## 7. Turning the Model into a Reproducible Benchmark Scenario

An example **load contract** in YAML to illustrate specification style, not an extra file you must create:

```yaml
scenario: netty-scenario-v1
environment:
  jdk: "17"
  netty_family: "4.1.x"
  transport: "TCP + TLS"
  machine_spec: "record CPU quota, memory, NIC, OS"
connections:
  concurrent_target: 10000
  new_per_second: 100
  mostly_idle_percentage: 70
traffic:
  arrival_model: open_loop
  offered_rps_steps: [1000, 2000, 3000, 4000]
  burst_multiplier: 5
  burst_duration_seconds: 10
  mix:
    read: 70
    write: 25
    heartbeat: 5
  payload_distribution:
    "256B": 70
    "4KiB": 25
    "64KiB": 5
timing:
  warmup_seconds: 120
  measure_seconds: 600
  recovery_seconds: 120
slo_example:
  completed_success_ratio_min: 0.999
  e2e_p99_ms_max: 200
  recovery_after_burst_seconds_max: 30
measure:
  - scheduled_attempted_admitted_completed_timeout
  - client_latency_p50_p95_p99
  - eventloop_lag_and_cpu
  - worker_queue_wait_and_downstream_latency
  - heap_direct_memory_and_gc
  - outbound_writability_and_pending_bytes
  - active_connections_and_tls_handshakes
```

The numbers in the example are for the lesson only; fill them in from actual requirements. Record exact Netty/JDK versions, TLS cipher/provider, JVM flags, hardware, number of server instances, dataset/cache state, and network topology.

### 7.1. Minimum Suite of Scenarios Needed

| Scenario | How to Run | What It Measures |
| --- | --- | --- |
| Baseline | Low, steady load | Uncontended handler cost |
| Step load | Increase offered RPS in sufficiently long steps | Saturation point and p99 |
| Soak | Expected peak for many hours | Leaks, GC, FD/direct memory |
| Burst | 5× load for 10 seconds | Queue/reject and time-to-recover |
| Connection churn | Frequent TCP + TLS open/close | Accept, handshake CPU, cleanup |
| Slow reader | Client sends fast but reads responses slowly | `isWritable()`, pending bytes |
| Slow downstream | Simulated slow DB/RPC | Queue wait, admission, timeouts |
| Malformed input | Oversized/invalid frames | Decoder limits and resource safety |
| Failure/reconnect | Restart upstream / cut network | Retry storm, idempotency, recovery |

### 7.2. A Meaningful Benchmark Loop

1. **Standardize machine and dataset:** fix topology, CPU quota, memory, JVM version, GC, TLS settings, and controlled cache state.
2. **Warmup:** allow JIT and connection pools to stabilize; run a separate cold-start test if needed.
3. **Emit load on schedule:** distinguish scheduled vs actual sends; do not let the generator bottleneck silently.
4. **Measure both sides:** client end-to-end latency, server metrics, and downstream metrics over the same time window.
5. **Hold background variables constant:** same scenario/machine/dataset when changing a parameter; repeat multiple times to check variance.
6. **Verify overload:** do not measure only the prettiest throughput point; inspect memory, reject rate, backlog, and recovery after the burst ends.
7. **Record results including errors:** report percentiles, sample counts, timeouts, failed, rejected, offered/admitted/completed, and resource peaks.
8. **Define rollback criteria:** if throughput improves but errors or p99 violate the SLO, the change may be unacceptable.

**Signal to keep separate:** a successful Netty write future does not prove the client finished reading the response; only the client can measure end-to-end latency per the service contract.
## 8. Java Netty Example: Placing Minimal Measurement Points Before Tuning

The sample below uses **Netty 4.1.x, JDK 17** with a TCP line protocol to illustrate recording counters at meaningful boundaries. The example **does not run TLS or real business logic**, so its throughput must not be used to claim capacity for a production service using TLS, databases, or large payloads.

### 8.1. TCP Line Server with Frame Limits and Metrics

```java
// MeasuredLineServer.java -- Netty 4.1.x / JDK 17
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

public final class MeasuredLineServer {
    // Counters shared across multiple EventLoops.
    private static final LongAdder OPEN_CONNECTIONS = new LongAdder();
    private static final LongAdder RECEIVED_FRAMES = new LongAdder();
    private static final LongAdder WRITE_OK = new LongAdder();
    private static final LongAdder WRITE_FAILED = new LongAdder();
    private static final LongAdder OVERLOADED = new LongAdder();

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();

        // Reporter does not run on the Netty EventLoop.
        ScheduledExecutorService reporter =
                Executors.newSingleThreadScheduledExecutor();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, io)
                    .channel(NioServerSocketChannel.class)
                    .childOption(
                            ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("decode",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encode",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("handler",
                                            new MeasuredHandler());
                        }
                    });

            Channel server = bootstrap.bind(9001).sync().channel();
            System.out.println("Measured TCP line server on :9001");

            reporter.scheduleAtFixedRate(() -> {
                System.out.printf(
                        "connections=%d received=%d ok=%d "
                        + "failed=%d overloaded=%d%n",
                        OPEN_CONNECTIONS.sum(),
                        RECEIVED_FRAMES.sum(),
                        WRITE_OK.sum(),
                        WRITE_FAILED.sum(),
                        OVERLOADED.sum());
            }, 5, 5, TimeUnit.SECONDS);

            // Wait outside the EventLoop; server runs until the listener closes.
            server.closeFuture().sync();
        } finally {
            reporter.shutdownNow();
            boss.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class MeasuredHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        public void channelActive(ChannelHandlerContext ctx)
                throws Exception {
            OPEN_CONNECTIONS.increment();
            super.channelActive(ctx);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            OPEN_CONNECTIONS.decrement();
            super.channelInactive(ctx);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            RECEIVED_FRAMES.increment();

            // This is only a Netty outbound signal, not
            // proof that business workers/DB still have capacity.
            if (!ctx.channel().isWritable()) {
                OVERLOADED.increment();
                ctx.close(); // Demo: do not accumulate more responses.
                return;
            }

            // Simulate a fixed response without blocking the EventLoop.
            ctx.writeAndFlush("OK\n")
                    .addListener((ChannelFutureListener) future -> {
                        if (future.isSuccess()) {
                            WRITE_OK.increment();
                        } else {
                            WRITE_FAILED.increment();
                            ctx.close();
                        }
                    });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            WRITE_FAILED.increment();
            ctx.close();
        }
    }
}
```

In the example:

- `RECEIVED_FRAMES` counts **frames that passed the decoder**, not TCP bytes or complete business requests under a real contract.
- `WRITE_OK` counts successes of the Netty write future, not the number of responses the client received/read.
- `OPEN_CONNECTIONS` counts sockets active at the handler, not in-flight requests.
- `OVERLOADED` only measures one non-writable outbound condition. It does not measure worker queues, database pools, or overall admission.
- `LongAdder.sum()` is a snapshot in a multithreaded environment, suitable for observation; **do not use** it as an atomic admission mechanism.
- `LineBasedFrameDecoder(4096)` blocks oversized frames. Do not remove the max frame length to benchmark throughput.
- There is no p95/p99 measurement. For a real benchmark, add a histogram and client-observed latency; do not measure by logging every request on the EventLoop.

Returning a tiny `OK` helps isolate I/O and partial codec costs, but to measure a real application you must replace the workload with the actual request/response mix, business service time, TLS, and corresponding failure scenarios. When evaluating real load capacity, benchmark with an **independent client workload generator**, rather than extrapolating from echo server counter rates.

### 8.2. A Meaningful Benchmark Result Record

```text
Scenario:          netty-scenario-v1
Scheduled load:    3000 requests/s
Actual send rate:  (must measure)
Server admitted:   (must measure)
Client completed:  (must measure)
Client timeout:    (must measure)
Rejected:          (must measure)
Client E2E p50:    (must measure)
Client E2E p95:    (must measure)
Client E2E p99:    (must measure)
EventLoop lag p99: (must measure)
Worker queue p99:  (must measure)
Heap/direct peak:  (must measure)
TLS handshake p99: (must measure)
Time-to-recover:   (must measure)
```

The "(must measure)" markers are intentional placeholders, **not actual data**. Reports must include sample counts, measurement duration, and how error/timeout request latencies are handled in statistics.

## 9. Reading Metrics to Identify Bottlenecks

### 9.1. Metric Groups to Collect

| Group | Metrics | Signals to Watch For |
| --- | --- | --- |
| Transport | active connections, connect rate/failures, packet/byte rate | Connect surge, hitting FD/kernel limits |
| EventLoop | thread CPU, event-loop lag, handler execution time | Loop blocked or hot spot |
| Decoder | frame size, reject size, decode errors, allocations | Malformed input or large payloads |
| Memory | heap, direct memory, RSS, GC pauses, leak reports | `ByteBuf` held too long, excessive allocations |
| Business | active workers, queue depth, queue wait, completion rate | Worker saturation or WIP saturation |
| Downstream | DB/RPC latency, pool wait, timeout/retry | Bottleneck lies outside Netty |
| Outbound | `isWritable()` transitions, pending write bytes | Slow-reading client or congested network |
| TLS | handshake rate/time/failures, cipher/provider | CPU/latency scaling with connection churn |
| Client | scheduled/attempted/completed, p50/p95/p99, timeout | Whether end-to-end SLO is met |
| Stability | time-to-recovery, reconnects, reject/drop rates | Recovery after peaks and failures |

Note metric overhead: detailed histograms, tracing, or logging can skew results at very high message rates. Control label cardinality; do not attach a unique request ID or Channel ID to every series. Sample traces for analysis instead of logging entire payloads.

### 9.2. Interpreting Counterintuitive Signals

- **Low EventLoop CPU but high p99:** could be DB, locks, network, or slow clients. Do not increase EventLoops before seeing evidence.
- **Throughput plateaus while queues grow:** service rate is near its ceiling. Increasing queue length mainly worsens tail latency; reduce load, increase capacity of the bottleneck, or reject.
- **Direct memory grows while heap is stable:** inspect `ByteBuf.retain()/release()`, queued payloads, TLS buffering, and Channel count; do not look only at the heap chart.
- **High server writes/s but low client success:** many writes are not received by the peer, clients are timing out, or there are format/framing errors; measure on the client side and trace request IDs.
- **p99 looks very low while many requests time out:** the report may exclude failed requests from the latency set or suffer from coordinated omission. Cross-check against offered load and total request counts.
- **Increasing EventLoop count does not reduce CPU:** the bottleneck may be shared resources, GC, the TLS provider, or downstream.
- **The system does not crash but recovers very slowly after a burst:** likely due to an oversized backlog. Set WIP limits, queue wait budgets, and a fail-fast policy.

### 9.3. Testing One Change with Expected Outcomes

Instead of "increase buffer because latency is high," formulate a falsifiable experiment:

> Under open-loop 3,000 RPS, worker queue wait p99 is high while EventLoop lag is low and the worker pool is full. The hypothesis is that throughput is constrained by downstream. If we add safely verified downstream concurrency and bound the queue by deadline, completion rate will increase or wait time will drop without saturating the DB.

After the change, re-run the **same** workload and compare client p99, success rate, queue wait, CPU, memory, and downstream health. If throughput increases but errors or tail latency violate the SLO, the change must be re-evaluated. Do not change worker count, queue capacity, EventLoop count, and TCP buffers simultaneously and attribute the benefit to a single factor.

## 10. Common Mistakes

| Wrong Practice | Consequence | Fix |
| --- | --- | --- |
| Sizing thread count by Channel count | Too many threads, context switching | Measure event-loop CPU/lag under realistic load |
| Benchmarking only a single 16 B frame | Hides payload/allocator/TLS costs | Use realistic frame and response distributions |
| Measuring only successful requests | Hides timeouts/rejects and tail | Report offered/admitted/completed/failed |
| Using closed-loop for scheduled sources | Load self-throttles when server slows | Use open-loop and detect coordinated omission |
| Using nearly unbounded queues | Heap/direct memory and latency grow | Bounded queues, deadlines, admission control |
| Increasing `SO_BACKLOG` to cure a slow DB | Wrong bottleneck layer | Measure accept path and downstream separately |
| Increasing `WRITE_BUFFER_WATER_MARK` to cure slow clients | Retains more outbound bytes | Limit writes, apply backpressure |
| Treating `isWritable()==true` as DB capacity | Uncontrolled business queue | Downstream quotas and WIP limits |
| Disabling TLS in production benchmarks | Misses real CPU/handshake/latency | Test TLS/mTLS per actual policy |
| Using TLS trust-all for convenience | Invalidates security properties | Keep certificate validation |
| Picking max throughput right before OOM | No headroom, poor recovery | Choose healthy operating region within SLO |
| Changing multiple parameters at once | Cannot tell which change caused the effect | Hold conditions fixed, one hypothesis at a time |
| Not measuring the load generator | Actual RPS is lower than target | Observe generator CPU/GC/client scheduling delay |
| Confusing server write success with business success | Wrong end-to-end conclusions | Client ACK/transaction-aware instrumentation |

### Checklist Before Finalizing Configuration

- [ ] Workload mix, connection churn, payload distribution, and bursts are documented as a contract.
- [ ] SLOs exist for completed throughput, p95/p99, error rate, resource caps, and time-to-recovery.
- [ ] Open-loop/closed-loop choice is explicit; all metrics include offered/attempted/completed.
- [ ] Measurements exist from both client and server, without excluding timeouts from reports.
- [ ] Frame/body limits, TLS authentication, ByteBuf ownership, and backpressure remain intact.
- [ ] Soak, slow-reader, overload, and reconnect tests are included alongside steady state.
- [ ] Load generator hits no bottleneck, or any generator limits are reported.
- [ ] Every configuration change has a hypothesis, baseline, rollback condition, and reproducible results.

## 11. Practice Exercises

### Exercise 1 — Build an IoT Workload Model

A service has 8,000 Channels: 80% send a heartbeat every 30 seconds, 20% send 5 telemetry frames/s. Frames are 512 B and ACKs are 64 B. Calculate the average messages/s and inbound/outbound payload rates under these assumptions, then state what else is needed to estimate TLS, reconnect surges, and peaks.

### Exercise 2 — Apply Little's Law Properly

A system completes an average of 2,000 requests/s with an average response time of 40 ms. Calculate the average number of requests in the system. Why is this number **not** p99 concurrency, and why should it not be used directly as queue capacity?

### Exercise 3 — Identify Coordinated Omission

A benchmark targets 3,000 RPS, but while the server slows down, the load generator only sends 2,100 RPS and reports p99 = 20 ms for successful requests. Explain why you cannot conclude the system sustains 3,000 RPS at that p99, and specify which additional numbers must be reported.

### Exercise 4 — Locate the Bottleneck Before Adding Threads

At 3,000 RPS, EventLoop CPU is 40%, DB p99 = 800 ms, the worker queue grows steadily, and request timeouts increase. Propose three measurements/tests to identify the cause. Would increasing `NioEventLoopGroup` help? When is an admission limit needed?

### Exercise 5 — Test Slow Readers and Recovery

Clients continue sending requests but read responses very slowly. Design a scenario measuring `Channel.isWritable()`, outbound pending bytes, WIP, direct memory, p99, and overload errors. Once the burst stops, what proves the system has recovered? Why does increasing the write buffer not fix congestion by itself?

### Exercise 6 — Reviewable Engineering Decision

Choose two different configuration values for a Netty hypothesis (for example, EventLoop count or queue capacity). Write a one-page specification: fixed workload, SLO, load generation method, metrics, repeat runs, required comparison data, and conditions for rejecting the new configuration.

### Self-Check Questions

1. Why can 10,000 connections generate vastly different levels of load?
2. How do offered load, admitted load, and completed throughput differ?
3. When is open-loop more appropriate than closed-loop?
4. Why can't p99 latency replace average time in Little's Law?
5. Which layers do `WriteBufferWaterMark` and `SO_BACKLOG` bound?
6. When should you increase EventLoops versus optimizing downstream?
7. Do non-TLS benchmarks apply to production TLS/mTLS?
8. Why does time-to-recovery matter when a system uses backpressure?

**Core takeaway:** The load model is the input to every Netty tuning decision. Quantify connection lifecycles, request arrivals, message mix, payload sizes, service times, TLS, bursts, and SLOs first; measure end-to-end from the client alongside server resources; identify the bottleneck before adjusting `EventLoop`, worker pools, decoders, `ByteBuf`, and buffers/watermarks. A good configuration is one that **meets objectives under representative load and recovers in a controlled manner**, not the one with the largest thread count or buffer size.
