# Slow Consumer Experiment to Observe Demand and Memory Usage

In realtime systems, a producer can generate data faster than a consumer can process it. For instance, a server emits 100 events per second while a client UI can process only 20 events per second. If data keeps getting queued in an unbounded queue, latency and memory usage grow over time. If the reactive stream propagates consumption demand back to the producer, the source can slow down emission and keep pending data steady.

RSocket supports demand-based flow control via `REQUEST_N` frames. The receiver requests the next number of payloads it can accept; the sender emits only within the granted demand. The most effective way to understand this mechanism is to run a controlled experiment: hold payloads and source load constant, vary consumer speed, and observe demand, throughput, queues, and memory.

This article walks through building an experiment with Java, Spring Boot, Reactor, and RSocket; comparing a backpressure-aware source with a source that must buffer; measuring heap and direct memory; calculating queue growth rates; and interpreting results to pinpoint bottlenecks.

## 1. Experiment Goals and Model

The experiment aims to answer four questions:

1. When the client processes slowly, how does demand from the client propagate back to the publisher on the server?
2. Does the producer honor demand and slow down emission, or keep generating data?
3. How fast does the queue grow when emission rate exceeds consumption rate?
4. How do heap usage, direct memory, allocation rate, and GC change across handling approaches?

Basic model:

```mermaid
flowchart LR
    P[Server producer] -->|RSocket PAYLOAD| N[RSocket connection]
    N --> C[Slow client consumer]
    C -->|REQUEST_N| N
    N -->|Propagated demand| P
    P --> M[Metrics: emitted, requested]
    C --> Q[Metrics: received, processed]
```

In RSocket request-stream, the client is the consumer of the server-emitted stream. The client sends initial demand in `initialRequestN`, then sends `REQUEST_N` when it needs more payloads. The RSocket runtime maps Reactive Streams demand into protocol-layer flow control. The server-side publisher receives demand and decides when to emit the next item.

With request-channel, the same principle applies independently in both directions: the client grants demand for events sent back by the server; the server grants demand for commands sent up by the client. The first experiment should isolate one direction to make metrics easy to read before running a bidirectional channel.

## 2. Environment Setup and Controlled Variables

You can use a Spring Boot application hosting an RSocket server alongside a separate client. Choosing TCP or WebSocket transport does not change the experiment's objective: measuring demand at the publisher, consumption rate at the subscriber, and process memory.

Keep the following factors constant across runs:

- Same number of clients and concurrent streams.
- Same average payload size.
- Same run duration and warm-up duration.
- Same JVM heap limit, JDK, Reactor, and rsocket-java versions.
- Same transport, network latency, and keepalive configuration.
- Same metric recording; do not enable debug logging for every payload in one run and disable it in another.

An illustrative starting configuration:

| Parameter | Test value |
|---|---:|
| Periodic source emission rate | 100 payloads/second |
| Consumer processing rate | 10 payloads/second |
| Average payload | 1 KiB |
| Observation window | 60 seconds |
| Bounded buffer in buffer scenario | 10,000 payloads |
| Client count | 1 first, then scale up |

These are sample values to highlight trends, not production settings. Run one baseline with a fast consumer, one with a slow consumer, and repeat each scenario several times after warm-up.

## 3. Scenario A: Publisher Honors Demand

First, use a reactive source able to emit on demand. `Flux.range` is finite and demand-aware: it does not need to pre-create all items and place them in a queue. When downstream requests more, the publisher emits more items.

### 3.1. Data-Emitting Server

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

record LabSample(long sequence, String payload) {}

@Controller
class FlowControlController {

    private final AtomicLong emitted = new AtomicLong();
    private final AtomicLong requested = new AtomicLong();

    @MessageMapping("lab.samples")
    Flux<LabSample> samples() {
        return Flux.range(1, 200)
            .map(sequence -> new LabSample(
                sequence,
                "x".repeat(1024) + sequence
            ))
            .doOnRequest(n -> {
                long total = requested.addAndGet(n);
                log.info("server demand n={}, total={}", n, total);
            })
            .doOnNext(sample -> {
                long total = emitted.incrementAndGet();
                log.debug("server emitted sequence={}, total={}",
                    sample.sequence(), total);
            })
            .doFinally(signal ->
                log.info("sample stream finished: {}", signal)
            );
    }
}
```

The publisher emits up to 200 samples. `doOnRequest` logs items requested by downstream; `doOnNext` counts emitted samples. When the client requests fewer items, the server does not need to push all 200 samples into memory upfront.

In the example, each payload allocates a distinct string roughly 1 KiB plus the sequence suffix. This gives payloads a more realistic memory footprint than sharing a single constant string across all samples. Heap object size remains larger than content size due to headers and object graphs.

### 3.2. Intentionally Slow Client

To simulate a slow consumer, use an asynchronous processing step with a delay. Avoid `Thread.sleep()` inside `onNext`, as it blocks processing threads and skews the experiment.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

AtomicLong processed = new AtomicLong();

Flux<LabSample> remoteSamples = requester
    .route("lab.samples")
    .retrieveFlux(LabSample.class)
    .doOnRequest(n ->
        log.info("client requests n={}", n)
    );

remoteSamples
    .concatMap(sample ->
        Mono.delay(Duration.ofMillis(100))
            .thenReturn(sample),
        1
    )
    .doOnNext(sample -> {
        long total = processed.incrementAndGet();
        log.debug("client processed sequence={}, total={}",
            sample.sequence(), total);
    })
    .blockLast();
```

`concatMap(..., 1)` processes each sample sequentially with a prefetch of one item in the illustrative pipeline. `Mono.delay` simulates ~100 ms of async processing per sample, equivalent to roughly 10 samples/second. Only after finishing the current item does the pipeline request another item.

In real applications, do not call `blockLast()` on a WebFlux or Netty event loop. This snippet fits a standalone load-generator/test runner client; when integrating into a reactive application, compose the publisher into the existing lifecycle.

### 3.3. Observing Demand

When running Scenario A, compare:

- Total demand requested by the client.
- Total demand seen by the server at its publisher.
- Number of payloads emitted by the server.
- Number of payloads processed by the client.
- Number of pending payloads and active streams.

`doOnRequest` may receive batched demand requests from operators or the runtime. Each payload does not necessarily correspond to its own separate `REQUEST_N` frame. What matters is that total demand and emitted items obey bounds; when the consumer is slow, actual emission speed drops in line with consumption progress rather than creating an unbounded backlog.

## 4. Scenario B: Clock-Driven Source Requiring Buffering

Not every data source can stop when the consumer is slow. A sensor, external callback, or scheduler may generate events on a fixed schedule. `Flux.interval` is an easy-to-observe example: it emits ticks on a schedule. If downstream cannot keep up, the timed source cannot simply wait for demand like `Flux.range`.

In Reactor, `onBackpressureBuffer(capacity)` decouples the emitting source from downstream speed via a bounded buffer:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import reactor.core.publisher.Flux;

AtomicLong produced = new AtomicLong();
AtomicLong delivered = new AtomicLong();

Flux<LabSample> scheduledSamples = Flux
    .interval(Duration.ofMillis(10))
    .map(sequence -> new LabSample(
        sequence,
        "x".repeat(1024) + sequence
    ))
    .doOnNext(sample -> produced.incrementAndGet())
    .onBackpressureBuffer(10_000)
    .doOnNext(sample -> delivered.incrementAndGet());
```

The source emits ticks roughly 100 times per second. The buffer holds items that cannot yet be forwarded because downstream is slow. When the buffer hits the 10,000-item limit, the operator emits an overflow error per this overload's default behavior. The application must catch the error, record metrics, and decide to stop, retry, drop, or reject data according to contract.

The difference `produced - delivered` estimates items generated that have not yet exited the buffer. When interpreting numbers, account for in-flight items, prefetches, and other queues in the pipeline. To measure queue depth accurately, use an application-managed queue with a dedicated gauge rather than inferring it from two counters.

Do not use an unbounded `onBackpressureBuffer()` for long-lived streams in production. If the producer remains faster than the consumer, the buffer can grow until the JVM runs out of heap. The unbounded variant should only serve as a control in a short, heap-bounded, monitored lab run.

## 5. Scenario C: Request-Channel with Asymmetric Slowness in Two Directions

After understanding one direction, expand to request-channel. The client sends commands to the server and receives acknowledgments/events back within the same interaction. The server may process commands slowly; the client may also consume acknowledgments slowly. Each direction has its own demand.

### 5.1. Server Processing Commands Sequentially

```java
record LabCommand(long id, String action) {}
record LabAck(long id, String status) {}

@MessageMapping("lab.commands")
Flux<LabAck> handleCommands(Flux<LabCommand> commands) {
    return commands.concatMap(command ->
        Mono.delay(Duration.ofMillis(50))
            .thenReturn(new LabAck(command.id(), "ACCEPTED")),
        1
    );
}
```

The server simulates 50 ms processing time per command, giving a maximum processing capacity of roughly 20 commands/second if response demand is not the bottleneck. `concatMap` preserves order and limits prefetch to one item. If the client sends commands faster, server demand throttles the client → server direction.

### 5.2. Client Generating Fast Commands and Processing Acknowledgments Slowly

```java
AtomicLong commandsProduced = new AtomicLong();
AtomicLong acknowledgementsProcessed = new AtomicLong();

Flux<LabCommand> commands = Flux
    .interval(Duration.ofMillis(10))
    .map(id -> new LabCommand(id, "UPDATE"))
    .doOnNext(command -> commandsProduced.incrementAndGet())
    .onBackpressureBuffer(256);

Flux<LabAck> acknowledgements = requester
    .route("lab.commands")
    .data(commands)
    .retrieveFlux(LabAck.class)
    .doOnRequest(n ->
        log.info("client requests acknowledgements n={}", n)
    );

acknowledgements
    .concatMap(ack ->
        Mono.delay(Duration.ofMillis(100))
            .thenReturn(ack),
        1
    )
    .doOnNext(ack -> acknowledgementsProcessed.incrementAndGet())
    .take(Duration.ofSeconds(60))
    .blockLast();
```

This code generates commands on a schedule of 100 per second, while the server has a sequential processing capacity of roughly 20 commands per second. The client-side buffer is bounded at 256 commands; when full, the publisher signals overflow instead of continuing to grow memory. The client consumes acknowledgments at roughly 10 per second, so response demand can become the bottleneck and lower actual completion throughput below 20 commands per second. This creates pressure in both directions and lets you observe how response demand affects overall channel progress.

This is an intentionally illustrative load, not an optimal production command model. In practice, critical commands should not be dropped silently; explicitly decide whether to reject new commands, persist durably, or signal overload. Run each direction separately first, then run both together to avoid difficulty pinpointing the source of backlogs.

## 6. Calculating Queue Growth Rate

Let:

- \(\lambda_p\): producer payload generation rate (payloads/second).
- \(\lambda_c\): consumer payload processing rate (payloads/second).
- \(Q(t)\): number of payloads waiting in the buffer at time \(t\).
- \(S\): average payload size in bytes.
- \(O\): average object and queue-structure overhead per payload.

If the producer cannot stop and the buffer stores every payload, when \(\lambda_p > \lambda_c\), the backlog grows approximately as:

\[
Q(t) = Q(0) + (\lambda_p - \lambda_c)t
\]

Estimated memory for pending items:

\[
M(t) \approx Q(t)(S + O)
\]

This is an approximate model. Actual memory also depends on object graphs, alignment, compression, operator buffers, serializers, Netty, sockets, and GC.

### 6.1. Numerical Example

Suppose a producer creates 100 payloads/second, a consumer processes 10 payloads/second, and the observation window is 60 seconds. The backlog grows by approximately:

\[
(100 - 10) \times 60 = 5,400\text{ payloads}
\]

With an average payload of 1 KiB, raw content alone occupies roughly 5.27 MiB. Object headers, strings, references, queue nodes, and other buffers drive actual usage higher.

If a producer creates 1,000 payloads/second and a consumer processes only 200 payloads/second for 60 seconds, the backlog grows by 48,000 payloads, or roughly 46.9 MiB of raw content at 1 KiB per payload. An unbounded buffer will keep growing as long as the rate mismatch persists.

### 6.2. With a Bounded Buffer

With maximum buffer size \(B_{max}\), the approximate time to fill the buffer at steady rates when \(\lambda_p > \lambda_c\) is:

\[
t_{full} \approx \frac{B_{max} - Q(0)}{\lambda_p - \lambda_c}
\]

With a 10,000-item buffer, 100/second emission, and 10/second processing, the buffer fills in roughly 111 seconds if rates remain unchanged. A bounded buffer does not eliminate the rate mismatch; it forces the application to enforce a policy upon hitting the threshold: error, drop, persist durably, or reject new data.

## 7. Measuring Memory Properly

Do not inspect a single heap snapshot at one moment and conclude whether backpressure works. Measure multiple metrics concurrently and track trends throughout the experiment.

| Metric | Meaning | Tool / Observation Method |
|---|---|---|
| Heap used | JVM heap memory currently in use | Micrometer JVM metrics, JMX, VisualVM, or JFR |
| Heap after GC/live set | Live data remaining after GC collection | JFR, heap dump when needed, VisualVM |
| Allocation rate | Object allocation rate | JFR allocation events, profiler |
| GC pause/count | Garbage collection pressure and pause duration | `jvm.gc.pause`, JFR, GC logs |
| Direct buffer used | Off-heap direct buffer memory | `BufferPoolMXBean`, Micrometer buffer metrics |
| Process RSS | Total resident memory of the process | OS/container tools |
| Queue depth | Pending payload count | Application-instrumented gauge |
| In-flight payload | Payloads sent but not yet finished processing | Send/ack counters or event ID tracing |

RSocket over TCP typically uses Netty; part of the data may reside in direct buffers rather than the Java heap. Consequently, stable heap does not guarantee stable total process memory. Monitor direct memory and RSS as well. Conversely, rising RSS does not necessarily mean all of it is application queues; allocators may retain allocated arenas for reuse.

### 7.1. Monitoring with JFR and JMX

Java Flight Recorder (JFR) captures allocations, GC, threads, sockets, and runtime events. Java Mission Control can open JFR recordings to inspect allocation hot spots, GC pauses, and thread activity. VisualVM is useful for watching heap over time and taking heap dumps in test environments.

At the code level, `BufferPoolMXBean` reports direct/mapped buffer pool stats:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)
    .forEach(pool -> log.info(
        "bufferPool={} count={} usedBytes={} capacityBytes={}",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    ));
```

Sample these values periodically and record them as metrics. Do not trigger heap dumps or force full GCs repeatedly while measuring throughput, as those actions alter the very workload being observed. If a heap dump is needed, take it in a separate run or after recording the behavior.

### 7.2. Instrumenting Demand and Backlog

Maintain separate counters/gauges:

- `samples_requested_total`: total demand received at the publisher.
- `samples_emitted_total`: payloads emitted by the producer.
- `samples_received_total`: payloads received by the client.
- `samples_processed_total`: payloads finished processing by the client.
- `buffer_depth`: pending items inside an instrumented buffer.
- `buffer_overflow_total`: times the buffer hit its limit.
- `active_rsocket_streams`: active stream count.
- `processing_duration`: processing duration per payload.

Do not use per-payload IDs as metric labels, as cardinality will explode. Put event IDs in logs/traces; metrics should use low-cardinality labels like route, scenario, client group, or outcome.

## 8. Comparing Results Across Scenarios

After running with identical load and duration, results typically look like:

| Scenario | Demand and emission rate | Backlog | Expected memory | Long-running behavior |
|---|---|---|---|---|
| Fast consumer, demand-aware source | Consumer grants demand fast; producer emits per demand | Low | Stable | Completes quickly, minimal waiting |
| Slow consumer, demand-aware source | Demand granted slowly; producer slows emission | Low or bounded by prefetch | Relatively stable | Completion time grows; heap does not grow linearly with total runtime |
| Slow consumer, bounded-buffer source | Producer keeps emitting on schedule; buffer accumulates | Grows up to threshold | Grows to match capacity | Once full, overflows/drops/rejects per policy |
| Slow consumer, unbounded buffer | Producer keeps emitting faster than processing | Grows continuously | Grows with backlog | More frequent GC, rising latency, risk of `OutOfMemoryError` |
| Many streams under load | Demand and buffers scale by stream count | Depends per stream and total load | Total resources scale with stream count | May hit connection, heap, or direct memory limits |

If a demand-aware scenario still shows steady memory growth, check operators with prefetch/buffers, subscribers requesting unbounded demand, publishers emitting outside demand, and whether the application retains references to processed items. Backpressure cannot reclaim data accidentally retained in collections or caches.

## 9. Reading Signs When the Experiment Shows Issues

| Observation | Possible Cause | What to Check |
|---|---|---|
| `requested` grows slowly, `emitted` grows slowly, queue stable | Backpressure is throttling producer to match consumer | Verify latency and throughput align with processing speed |
| `produced` grows fast, `delivered` grows slowly, buffer depth grows | Producer cannot stop or operator is buffering | Inspect `onBackpressureBuffer`, interval source, and overflow policy |
| Heap grows, GC pauses grow, backlog grows | Queues or pending objects accumulating | Check queue depth, heap dominators, and allocation profile |
| Heap stable yet RSS/direct memory grows | Netty/direct buffers or native memory | Check `BufferPoolMXBean`, allocator metrics, and container memory |
| Buffer depth low yet latency high | Slow downstream processing or network latency | Measure per-step timing, thread scheduling, and dependencies |
| One stream stable yet many streams raise memory | Per-stream overhead or total concurrency | Scale stream count incrementally and measure per-stream resources |
| Buffer fills and stream errors | Capacity smaller than required backlog | Review capacity and choose business-appropriate overflow behavior |

Distinguish memory actively in use from memory allocated and retained by the JVM/Netty. After a buffer drains, heap live set may drop after GC, whereas RSS or direct memory pools may not drop immediately because allocators can retain regions for reuse.

## 10. Factors That Can Skew Results

A sound experiment avoids confounding factors:

1. **Shared payloads:** if every event points to the same object or constant string, backlog memory looks artificially low. Allocate distinct payloads matching real workload sizes.
2. **Excessive logging:** logging every payload increases allocations and I/O, making the consumer artificially slower. Use counters and periodic logs.
3. **JIT warm-up:** early seconds can behave differently before code is JIT-optimized. Run warm-up before capturing metrics.
4. **GC not yet triggered:** heap used may climb temporarily due to uncollected objects. Inspect allocation rate, live set, and GC events.
5. **Hidden buffers:** `flatMap`, `publishOn`, `delayElements`, `onBackpressureBuffer`, and other operators may have internal prefetches or queues. Inspect every operator's settings.
6. **Multiple clients:** stream and connection counts alter aggregate demand, buffers, and memory. Document concurrency for each run.
7. **Direct memory:** watching only heap can miss Netty and socket buffers.
8. **Varying payload sizes:** demand counts payloads, not bytes. Even a small demand window can hold many bytes if each payload is large.

Do not compare two runs if one enabled debug logging and the other disabled it, or if payloads, stream counts, heap limits, and observation durations differed.

## 11. Testing Bidirectional Request-Channel

After measuring request-stream alone, test request-channel with two independently slow consumers:

- Server processes client-sent commands slowly. Server demand throttles the client command producer.
- Client processes server-sent events slowly. Client demand throttles the server event producer.

Run three passes:

| Pass | Client sending commands | Client receiving events | Goal |
|---|---|---|---|
| 1 | Fast | Fast | Bidirectional baseline |
| 2 | Fast | Slow | Observe response demand and event buffer |
| 3 | Slow | Fast | Observe command demand and command buffer |

Then run both directions slow simultaneously. Track the command queue and event buffer separately; do not merge them into a single metric. If one direction stalls, the other direction may still progress within demand and stream lifecycle bounds, though both remain affected if the connection or channel closes.

When the client sends commands from an unpausable callback source, bound the client-side buffer. When the server emits events from an unpausable periodic source, bound the server-side buffer. Choose overflow policies per data type: critical commands typically need rejection or durable storage; telemetry state may fit latest/drop if business semantics allow.

## 12. Experiment Execution Procedure

Use the following procedure for repeatable, comparable results:

1. **Start and warm up:** launch server/client, establish the RSocket session, and run light load so JIT stabilizes.
2. **Measure baseline:** use a fast consumer and demand-aware publisher; record throughput, latency, heap, direct memory, and GC.
3. **Slow down consumer:** add an async delay; keep publisher, payloads, and stream count unchanged.
4. **Record demand:** capture `doOnRequest` on client/server alongside emitted, received, and processed counts.
5. **Switch source to clock-driven:** use `Flux.interval` and a bounded buffer to observe backlog behavior.
6. **Test overflow:** extend run duration until the buffer hits capacity; verify error/drop/reject matches configuration.
7. **Repeat with multiple streams:** step up concurrency and measure total memory as well as per-stream cost.
8. **Compare:** compare identical durations, payloads, JVM limits, and logging levels.
9. **Archive results:** record configuration, metric charts, JFR recordings, and conclusions per scenario.

## 13. Result Evaluation Checklist

After the experiment, verify:

- Did the slow consumer reduce client demand or shift it into smaller batches?
- Did the server publisher emit on demand, or did a buffering operator negate backpressure?
- Were `initialRequestN` and `REQUEST_N` values suited to processing speed?
- Did the backlog accumulate in the client, server, Reactor operators, Netty, or business queues?
- How did heap live set, direct memory, and RSS change under a slow consumer?
- Did buffers have clear capacities and business-appropriate overflow policies?
- Did concurrent streams scale memory linearly, in steps, or hit saturation?
- When canceling streams or closing connections, were queues and subscriptions released?
- Can results be reproduced under identical configuration and workload?

## 14. Conclusion

The slow consumer experiment shows the effect of backpressure most clearly when comparing a demand-aware publisher with a clock-driven source that must buffer. With a demand-aware source like `Flux.range`, a slow consumer slows producer emission; pending items remain bounded by demand, prefetch, and runtime buffers. With unpausable sources like callbacks or periodic ticks, data keeps arriving; if buffers grow unboundedly, memory scales with the producer-consumer rate gap.

Accurate measurement requires tracking demand, throughput, queue depth, heap, allocation rate, GC, direct memory, and RSS together. RSocket `REQUEST_N` counts payloads rather than bytes; payload size and resource limits are still required. In request-channel, measure both directions independently to identify which receiver is generating pressure. Experimental results ground choices of demand, prefetch, buffers, and overflow policies in real data instead of guesswork.
