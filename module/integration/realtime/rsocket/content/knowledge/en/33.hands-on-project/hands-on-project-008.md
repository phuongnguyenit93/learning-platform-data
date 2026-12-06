# Load Testing, Bottleneck Analysis, and Memory Limit Verification

A single RSocket application can multiplex many concurrent interactions over one TCP or WebSocket connection. Consequently, performance testing must examine request throughput, per-interaction latency, connection counts, resource consumption, and how the system behaves when consumers or dependencies slow down. Simply measuring requests per second in a short run is insufficient to conclude a system can run reliably in production.

This hands-on lab establishes a repeatable measurement workflow for Java and Spring Boot clients/servers. You will generate load with a real RSocket client, vary concurrency and payload sizes, observe CPU, event loops, GC, heap, and direct memory, and then identify safe operating limits through controlled load stepping. Results must be compared across matching transport, JVM settings, data, and environment configurations.

~~~mermaid
flowchart TD
    A["Define workload and SLOs"] --> B["Establish baseline"]
    B --> C["Step up load incrementally"]
    C --> D["Collect metrics and profiles"]
    D --> E{"Saturation signs?"}
    E -->|No| C
    E -->|Yes| F["Isolate CPU, I/O, event loop, GC, memory"]
    F --> G["Adjust one variable"]
    G --> H["Re-run identical scenario"]
    H --> I["Record capacity and limits"]
~~~

## 1. Defining Objectives and Workload Before Testing

Before running benchmarks, characterize a load profile close to production behavior. Identify whether clients use TCP or WebSocket, which interaction models dominate, payload sizes in both directions, concurrent connections, session lifetimes, message frequencies, and downstream dependencies called by handlers.

| Workload Aspect | Examples to Specify |
|---|---|
| Transport | RSocket TCP, RSocket over WebSocket, with or without TLS |
| Interaction | request-response, fire-and-forget, request-stream, request-channel |
| Payload | 64 B, 1 KB, 16 KB, 64 KB; JSON, CBOR, or production codec |
| Connections | 1, 10, 100, or target connection count; number of client processes |
| Concurrency | In-flight interactions per client |
| Arrival pattern | Closed-loop by concurrency or open-loop by arrival rate |
| Dependencies | Pure CPU handler, cache, database, HTTP service, or message broker |
| Duration | Warm-up, steady-state measurement window, cooldown between runs |

Choose SLOs to evaluate results, such as maximum p95 and p99 latency, maximum error rate, and required successful throughput. Derive thresholds from actual system requirements rather than using one generic number for every service. Record versions of JDK, Spring Boot, RSocket, Reactor, Netty, CPU count, container limits, JVM flags, and proxy configs so measurements are reproducible.

Distinguish between two load generation models:

- **Closed-loop:** each worker sends the next interaction only after the current interaction completes. This cleanly controls in-flight request count and works well for measuring throughput at a given concurrency. When the server slows down, the sending rate automatically drops; this can mask queueing delays under a fixed arrival rate.
- **Open-loop:** generates interactions on a schedule independent of response times. This tests how the system handles arrival rates that do not slow down with latency, though you must cap pending interactions and track dropped or rejected requests—otherwise the load generator itself can accumulate unbounded memory.

Do not compare closed-loop and open-loop results as though they represent identical workloads. When searching for saturation limits under rising load, run both models and state clearly how requests were generated.

## 2. Setting Up Repeatable Measurements

A basic measurement cycle should include:

1. Start the server and dependencies; wait for health checks to pass.
2. Open RSocket connections and complete Setup before timing business interactions.
3. Run a warm-up phase so JIT compilation, caches, connection pools, and allocators reach steady state.
4. Hold a constant load long enough to observe trends rather than capturing a brief spike.
5. Record successful throughput, p50/p95/p99 latencies, errors, timeouts, reconnects, and resource metrics.
6. Allow the system to return to baseline before starting the next step.
7. Repeat each configuration several times and compare medians alongside variance.

Initial experiment matrix example:

| Run | Client Connections | Concurrency per Connection | Payload | Goal |
|---|---:|---:|---:|---|
| A | 1 | 1 | 1 KB | Baseline latency |
| B | 1 | 32 | 1 KB | Multiplexing multiple interactions on one connection |
| C | 1 | 128 | 1 KB | Finding concurrency saturation point |
| D | 10 | 32 | 1 KB | Scaling physical connections |
| E | 10 | 32 | 16 KB | Measuring payload and serialization impact |
| F | 10 | 32 | 64 KB | Observing network throughput and memory |
| G | 10 | 32 | 1 KB | Simulating slow consumers or slow dependencies |

This is a starter matrix, not a recommended production configuration. After the baseline, change only one variable per run to isolate cause and effect. When comparing TCP and WebSocket, keep payload size, concurrency, connection count, TLS, handler, and benchmark host placement identical.

The load generator must have sufficient CPU, network bandwidth, and memory so it does not become the bottleneck itself. If the load generator's CPU saturates, the numbers do not reflect server capacity. For large loads, run multiple client processes or independent load generators and aggregate their metrics.

## 3. Generating Load with a Real RSocket Client

Do not use standard HTTP benchmarking tools to represent RSocket. HTTP tools do not execute RSocket Setup, `REQUEST_N`, `CANCEL`, or multiplex interactions within a single RSocket session. Use a real RSocket client calling the application's actual routes, codecs, metadata, authentication, and transport.

The example below assumes `requester` is already connected before measurement starts, `registry` is a Micrometer `MeterRegistry`, and route `bench.echo` returns a small reply. The pattern uses one RSocket session to measure multiplexing; run additional scenarios with multiple independent sessions to assess connection-level load distribution.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

record BenchRequest(long id, byte[] payload) {}
record BenchReply(long id, int payloadBytes) {}

public final class RSocketLoadScenario {

    public static void run(
            RSocketRequester requester,
            MeterRegistry registry,
            int totalRequests,
            int concurrency,
            int payloadBytes) {

        byte[] payload = new byte[payloadBytes];
        AtomicLong completed = new AtomicLong();
        AtomicLong failed = new AtomicLong();

        Timer latency = Timer.builder("rsocket.bench.latency")
                .publishPercentileHistogram()
                .register(registry);

        long startedAt = System.nanoTime();

        Flux.range(0, totalRequests)
                .flatMap(id -> Mono.defer(() -> {
                    Timer.Sample sample = Timer.start(registry);

                    return requester.route("bench.echo")
                            .data(new BenchRequest(id, payload))
                            .retrieveMono(BenchReply.class)
                            .doOnNext(reply -> completed.incrementAndGet())
                            .doOnError(error -> failed.incrementAndGet())
                            .doFinally(signal -> sample.stop(latency))
                            .onErrorResume(error -> Mono.empty());
                }), concurrency)
                .then()
                .block(Duration.ofMinutes(10));

        double elapsedSeconds =
                (System.nanoTime() - startedAt) / 1_000_000_000.0;

        System.out.printf(
                "completed=%d failed=%d elapsed=%.2fs throughput=%.1f req/s%n",
                completed.get(),
                failed.get(),
                elapsedSeconds,
                completed.get() / elapsedSeconds);
    }
}
~~~

Minimal matching server handler:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class BenchmarkHandler {

    @MessageMapping("bench.echo")
    Mono<BenchReply> echo(BenchRequest request) {
        return Mono.just(
                new BenchReply(request.id(), request.payload().length));
    }
}
~~~

This handler establishes only a baseline for the request-response path and codec. It does not represent business logic involving databases or heavy CPU work. Build dedicated scenarios for real routes with production metadata, authentication, TLS, proxies, and codecs enabled. For request-stream, consume the entire `Flux` and count items; avoid `collectList()` on large streams because it buffers everything in heap. For request-channel, measure both uplink client sends and downlink server responses, checking bidirectional demand/backpressure.

`concurrency` in the example refers to concurrent interactions over a single connection, not the count of TCP sockets. Raising concurrency from 32 to 128 increases in-flight requests without opening more physical connections. Create multiple `RSocketRequester` sessions in a separate scenario to measure connection count effects, handshakes, load balancer distribution, and session state overhead.

Micrometer `Timer` can publish histograms for computing p50/p95/p99 in metrics backends. Configure retention and buckets matching your latency SLOs. Never print only averages: a low mean can mask severe tail latency. For standalone benchmarks, HDR Histogram or an equivalent tool can record detailed latency distributions.

## 4. Interpreting Throughput, Latency, and Errors Properly

Record all of these metrics concurrently:

| Metric | Meaning | Warning Sign to Investigate |
|---|---|---|
| Offered rate | Interactions per second the client attempts to issue | Lower than configured may indicate a saturated load generator |
| Completed throughput | Successful interactions per second | Plateaus despite rising load indicates system saturation |
| p50 / p95 / p99 latency | Interaction completion time | p99 spiking before throughput drops often signals queueing or contention |
| Error / timeout rate | Failed or timed-out interactions | Rising with concurrency points to resource limits or failing dependencies |
| In-flight interactions | Sent interactions not yet completed | Growing continuously means arrival rate exceeds processing capacity |
| Connection count / reconnects | Open physical sessions and reconnect attempts | Rising reconnects can trigger a handshake storm |
| Payload throughput | Bidirectional bytes/second | Distinguishes CPU limits from network bandwidth saturation |

Always report both offered rate and completed throughput. If clients wait for a response before sending the next request, the send rate drops when the server slows down and hides what the system would face under open-loop traffic. Track rejected requests, dropped requests, and pending interactions; never exclude them from reports.

A load level is sustainable when completed throughput stays steady, p95/p99 stay within SLO, errors remain within bounds, in-flight requests and queues do not grow unchecked, and post-GC heap/direct memory do not creep upward over time. Document these conditions alongside the test config so others can reproduce the findings.

## 5. Isolating Bottlenecks Layer by Layer

When throughput stalls or latency climbs rapidly, investigate sequentially from client to server to dependencies. Never change thread pools, heap sizes, concurrency, and payload sizes simultaneously—otherwise you will not know which change caused the effect.

### 5.1. Checking the Load Generator and Network

Measure CPU, heap, network, and socket counts on the load generator. Check whether the client is burning CPU serializing payloads, logging every request, or running on an undersized event loop. Run the client on a separate machine from the server so they do not contend for CPU and memory. Compare bytes sent/received against expected payload sizes, factoring in codec, framing, TLS, and WebSocket overhead.

If a single RSocket connection hits a ceiling while the server still has spare capacity, run multiple independent sessions. RSocket multiplexes interactions over one connection, yet a single connection may not saturate all CPU cores or NIC queues across nodes. Behind a load balancer, the backend is typically selected at connection setup; adding more interactions onto an existing session will not rebalance them onto other nodes.

### 5.2. Checking CPU and Serialization

High CPU paired with flat throughput calls for profiling. Use Java Flight Recorder (JFR) or async-profiler to inspect time spent in serialization, business code, TLS encryption, compression, logging, or external libraries. Compare an empty handler against real handlers to estimate transport and codec overhead.

Check whether large payloads allocate temporary byte array copies or intermediate objects. JSON can incur substantial allocations and represent byte arrays differently from binary codecs. Benchmarks must use the production codec; changing codecs warrants its own separate experiment.

### 5.3. Checking Reactor and the Netty Event Loop

A Netty event loop serves multiple channels. A blocking call or long CPU-bound task on an event loop slows down many connections at once. Symptoms include rising latency across unrelated routes, busy event-loop threads, growing pending task queues, and thread dumps showing event loops waiting on JDBC, blocking HTTP, file I/O, or locks.

Never call `block()`, blocking JDBC calls, or long lock waits inside handlers running on the event loop. If calling a blocking API is unavoidable, offload that work to a dedicated scheduler and bound concurrency so it cannot build an unbounded queue. For reactive I/O, inspect connection pools and dependency wait times instead of blindly adding more event-loop threads.

### 5.4. Checking Dependencies and Pools

If handlers call databases, HTTP services, or brokers, separately measure dependency latency, active/pending pool connections, timeouts, and retries. An undersized pool creates queueing even when app CPU is low; an oversized pool can overwhelm the database or downstream service. Separate pure handler benchmarks from end-to-end benchmarks to pinpoint where time is spent.

### 5.5. Checking Backpressure and Queues

Monitor queued items, in-flight interactions, scheduler queues, and consumer rates. For request-stream/request-channel, verify publishers honor demand and consumers are not pushed data faster than they can process. Verify behavior when clients send `CANCEL` or disconnect mid-stream.

Operators like `collectList()`, `cache()` on large streams, unbounded `flatMap` concurrency, or unbounded `onBackpressureBuffer()` can cause memory to grow continuously. Use bounded concurrency, bounded buffers, and explicit overflow policies such as rejecting, controlled dropping, or failing according to business requirements. `limitRate` shapes upstream demand; it does not replace bounding every queue in the application.

## 6. Measuring Heap, Direct Memory, and Native Memory

Never equate JVM heap memory with total process memory. RSocket on Netty uses heap objects, direct buffers, thread stacks, metaspace, code cache, and other native regions. Inside containers, RSS/cgroup memory includes components that heap charts never show.

| Memory Region | Common Components | Observability Tools |
|---|---|---|
| Java heap | DTOs, Reactor objects, collections, queues, copied payloads | JFR, GC logs, `jcmd GC.heap_info`, heap histogram |
| Direct/NIO buffers | Off-heap `ByteBuffer`, I/O buffers | Micrometer `jvm.buffer.memory.used`, buffer pool MXBeans |
| Netty pooled buffers | Arenas, chunks, pooled direct/heap `ByteBuf` | Netty allocator metrics if exposed; RSS and direct memory |
| Metaspace / code cache | Class metadata and JIT-compiled code | Native Memory Tracking, JVM memory metrics |
| Thread stacks | Event-loop, worker, and other thread stacks | Thread count, NMT, RSS |
| Native/other | TLS, allocators, JNI, native libs, and mappings | NMT combined with OS/container metrics |

`jvm.buffer.memory.used` helps track NIO buffer pools but does not cover every native region or all internal Netty allocations. Netty manages direct buffers through its own allocator; expose metrics from the active allocator and cross-check against RSS. Native Memory Tracking (NMT) also does not account for all third-party native library allocations or every off-heap mapping.

A useful way to evaluate memory is comparing three checkpoints: before warm-up, after warm-up, and after sustained load followed by an idle period. Heap may grow during load and drop after GC; watch whether post-GC heap keeps climbing across cycles. Direct memory may remain retained inside pools for reuse rather than dropping immediately when traffic stops. Distinguish retained reusable pools from unbounded allocation leaks.

### 6.1. Observing Heap and GC

Launch the application with GC logging to inspect pause durations and collection frequency:

~~~bash
java \
  -Xms2g -Xmx2g \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags \
  -jar rsocket-service.jar
~~~

These heap values are examples for a benchmark host with ample RAM. In containers, ensure the sum of heap, direct memory, metaspace, thread stacks, code cache, and native overhead fits within the container memory limit. Setting `Xmx` equal to the entire container limit can cause the process to be OOMKilled before heap even reaches `Xmx`.

Commands for inspecting a running process:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jstat -gcutil <pid> 1000
~~~

`GC.class_histogram` can take noticeable time and pause the process on large heaps; run it only in test environments or after assessing impact. If taking a heap dump, ensure adequate disk space and follow operational procedures because dumping can trigger a long pause.

### 6.2. Observing Direct and Native Memory

Enable Native Memory Tracking (NMT) at startup:

~~~bash
java \
  -Xms2g -Xmx2g \
  -XX:NativeMemoryTracking=summary \
  -XX:MaxDirectMemorySize=1g \
  -jar rsocket-service.jar
~~~

These limits are illustrative only. `MaxDirectMemorySize` bounds certain JVM direct buffer mechanisms; it does not cap total native process memory. How Netty allocates direct memory also depends on its version, allocator, and configuration. Cross-check allocator metrics, NMT, and RSS rather than treating a single JVM flag as a complete ceiling.

Once the app is running, capture a baseline and compare diffs:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT must be enabled at JVM startup. It adds slight overhead and does not track all native allocations outside the JVM. In containers, also monitor RSS and cgroup memory usage to see actual process consumption.

If using Netty `PooledByteBufAllocator`, expose allocator metrics appropriate for your Netty version, such as arena count, allocation counts, and active heap/direct memory. Never query allocator metrics per message; collect them periodically via a metrics exporter. Pooled memory may stay allocated after load subsides for reuse, so observe long-term trends and active usage.

### 6.3. Checking for ByteBuf/Payload Leaks

If you suspect unreleased reference-counted buffers or retained `Payload` instances, enable leak detection in a test environment:

~~~bash
java -Dio.netty.leakDetection.level=advanced -jar rsocket-service.jar
~~~

Leak detection adds overhead and can produce verbose logs. Enable it only during controlled diagnostics; `paranoid` is far more expensive and unsuitable for production load tests. When a leak is reported, trace where the buffer was allocated and where ownership transfers or gets released. Check success, error, cancellation, and disconnect paths—stream cancellation paths are frequently overlooked.

## 7. Profiling with JFR and Analyzing Traces

JFR captures CPU samples, allocations, GC pauses, thread parks, monitor contention, socket I/O, and other JVM events. On JDKs supporting JFR, record a profile during a benchmark window:

~~~bash
jcmd <pid> JFR.start name=rsocket-load settings=profile duration=180s filename=rsocket-load.jfr
~~~

Open `rsocket-load.jfr` in Java Mission Control to inspect:

- Hot methods and CPU samples concentrated in handlers, serializers, codecs, or TLS.
- Allocations by class and call stack, especially byte arrays, buffer wrappers, and collections.
- GC pauses, allocation rates, and total time spent in garbage collection.
- Thread parking, monitor contention, and blocked event-loop threads.
- Socket read/write latencies when those events are enabled in the recording profile.

When profiling, keep the workload and duration identical to a reference benchmark run. Profiling introduces overhead; never substitute profiled numbers for unprofiled benchmark measurements. Archive the `.jfr` file, run configuration, and timestamps together for correlation with dashboards.

## 8. Finding Safe Concurrency and Memory Limits

Step up load incrementally and watch where any SLO criterion fails. For example, step concurrency `1 -> 8 -> 16 -> 32 -> 64 -> 128`, stopping or backing off if errors, queues, or memory grow uncontrollably. Under open-loop load, step arrival rates independently while capping maximum client-side concurrency to protect the load generator.

A safe operating limit should satisfy multiple conditions simultaneously:

- Successful throughput continues rising or holds steady at target.
- p95/p99 latencies remain within SLO.
- Errors, timeouts, cancellations, and reconnects remain within acceptable bounds.
- In-flight interactions and queues do not trend upward over time.
- Post-GC heap, direct memory, RSS, and cgroup usage do not drift dangerously near limits.
- GC pauses, CPU, and event loops retain headroom for realistic traffic bursts.

Never pick the highest load level where the benchmark barely survives. Select a level below saturation to leave headroom for traffic spikes, deployments, reconnect storms, and slow dependencies. Specific headroom depends on your workload characteristics and SLOs.

### Memory Stress Experiment

1. Run a baseline with small payloads and low concurrency; record heap, direct memory, RSS, and GC.
2. Step up payload sizes while keeping concurrent interactions constant.
3. Keep payload size fixed and increase concurrency to test live object/buffer counts.
4. Introduce a slow consumer to observe queueing and backpressure.
5. Stop generating load and observe how long the system takes to return to idle state.
6. Repeat multiple load/idle cycles to detect upward memory drift across cycles.
7. Run a separate pass with Netty leak detection if metrics suggest buffer leaks.

If heap rises and stabilizes after GC, it likely reflects the working set or warmed caches. If post-GC heap climbs cycle after cycle, inspect object retention, unbounded caches, lingering subscribers, queues, and retained collections. If heap stays flat while RSS/direct memory keeps climbing, inspect the Netty allocator, native allocations, thread counts, and memory mappings.

## 9. Lab Exercise: Producing a Capacity Report

Run the exercise on an RSocket service containing at least one request-response route and one stream route. If no business handler exists yet, use `bench.echo` as the baseline and add a handler simulating CPU or dependency work. Test over TCP first, then over WebSocket if the application supports both.

Record results in the following table for each run:

| Field | Values to Record |
|---|---|
| Build / commit / JDK | Server, client, and JDK versions |
| Transport / TLS / proxy | TCP or WebSocket, TLS, proxy path |
| Connections / concurrency | Physical sessions and concurrent interactions per session |
| Payload / interaction | Size, codec, and request type |
| Offered / completed rate | Requests/sec offered and completed |
| Latency | p50, p95, p99, and max |
| Errors | Timeouts, protocol errors, disconnects, reconnects |
| CPU / network | Client/server CPU and bytes sent/received |
| Memory / GC | Post-GC heap, direct buffers, RSS, GC pauses |
| Conclusion | Bottleneck, sustainable load, and chosen headroom |

After running the tests, answer these questions:

1. As concurrency increases, up to what point does throughput scale and where does p99 begin climbing?
2. Does a single session saturate before multiple sessions? What does this indicate about multiplexing and connection distribution?
3. How do larger payloads affect CPU, network bandwidth, and memory?
4. When a consumer slows down, are queues bounded? Does backpressure propagate upstream to the publisher?
5. Do post-GC heap and direct memory stabilize across repeated load/idle cycles?
6. What do JFR traces show as the dominant time consumer: handler, codec, event loop, or dependencies?
7. Which concurrency level meets SLOs while preserving adequate headroom?

## 10. Pre-Publication Checklist

- [ ] Used a real RSocket client with matching transport, route, codec, metadata, and TLS.
- [ ] Documented closed-loop vs. open-loop; reported both offered rate and completed throughput.
- [ ] Separated physical connection count from per-connection interaction concurrency.
- [ ] Included warm-up, steady-state measurement windows, and repeated runs.
- [ ] Monitored client, server, proxy, and dependencies concurrently.
- [ ] Reported p50/p95/p99, errors, timeouts, reconnects, and in-flight counts.
- [ ] Tracked heap, GC, direct buffers, Netty allocator, RSS, and cgroup metrics.
- [ ] Verified queues and backpressure under slow consumers.
- [ ] Used JFR or a profiler to confirm bottlenecks before tuning.
- [ ] Recorded JVM flags, container limits, versions, and workload for reproducibility.
- [ ] Chose capacity below saturation and documented headroom alongside SLOs.

A useful benchmark shows how many interactions the system completes under stated conditions, how latency distributes, and how resource usage scales with load. Re-run the exact same workload after each optimization; conclude an improvement only when throughput, tail latency, errors, and memory are all compared under identical conditions.
