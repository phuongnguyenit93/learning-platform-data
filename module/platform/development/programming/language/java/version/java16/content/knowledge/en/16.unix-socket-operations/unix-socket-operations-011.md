# Measuring Latency, Throughput, and Copy Counts with Representative Workloads

To know whether Unix-domain sockets fit an application, you must measure using a workload close to how the application actually sends and receives data. A single throughput number or a single timing measurement for one message is not enough to draw conclusions. Measure at least latency percentiles, completed operations per second, bytes transferred per second, and copy/allocation costs in the data path.

Java 16 adds Unix-domain sockets to NIO via `StandardProtocolFamily.UNIX`, `SocketChannel`, and `ServerSocketChannel`. This API lets you use the same channel, `ByteBuffer`, and `Selector` model to build IPC on the same machine. However, actual performance depends on payload size, client count, framing style, blocking/non-blocking mode, buffers, operating system scheduling, and how the application processes data.

## 1. Define the metrics to measure accurately

Before running benchmarks, precisely define what each metric means:

| Metric | Meaning | How to report |
| --- | --- | --- |
| Latency | Time from when the client starts an operation until it receives the complete corresponding response. | p50, p95, p99, optionally adding p99.9 and max. |
| Throughput | Number of request/response operations completed per unit of time. | operations/second or requests/second. |
| Byte throughput | Total payload bytes processed per unit of time. | MiB/s or GiB/s; specify whether counting one-way or both request and response. |
| Copy count | Number of explicit copies in application code. | Copies/operation and application-requested copied bytes/operation. |
| Allocation rate | Amount of objects or bytes allocated on the data path. | bytes/operation, MB/s, and GC activity. |

Request/response round-trip time (RTT) includes writing the request, transferring over IPC, server processing, writing the response, and reading the complete response on the client. It is not one-way latency. Measuring one-way latency requires synchronized clocks and appropriate methods; do not take timestamps from two processes and subtract them directly without controlling clock skew.

Throughput should count completed operations, not just `write()` calls. `SocketChannel.write()` and `read()` may process fewer bytes than the buffer requests, so benchmarks must handle partial writes/reads and define message boundaries clearly.

## 2. Choose workloads representative of the application

Benchmarks must reflect both data shapes and how the client/server interact. A starting matrix might include:

| Workload group | Suggested payload | Interaction pattern | What to observe |
| --- | --- | --- | --- |
| Small messages | 32–256 bytes | Sequential request/response | RTT, syscalls, and per-message overhead. |
| Medium messages | 1–8 KiB | Request/response or small batches | Balance between latency and throughput. |
| Large payloads | 64 KiB–1 MiB | Streaming or framed transfer | Throughput, allocation, and copy cost. |
| Multiple clients | Production payload sizes | Concurrent clients | Contention, scheduling, and fairness. |
| Bursts | Groups of requests arriving back-to-back | Burst then idle | Queueing, backpressure, and p99. |

These sizes are only starting points for exploration. Replace them with payload distributions from production or API contracts. If the application sends mostly 100-byte messages and occasionally sends 2 MiB, a benchmark using only fixed 64 KiB payloads will not accurately reflect the workload.

Beyond payload size, simulate:

- Number of concurrent clients and reused connections.
- Ratio of request/response, one-way messages, or streaming.
- Amount of server processing after receiving a message.
- Batch size and flush frequency if the protocol buffers at the application layer.
- Producer speed exceeding consumer speed to observe backpressure.
- Frequent new connections versus long-lived connections.

For stream-style Unix-domain sockets, message boundaries are not preserved automatically. The protocol must define its own framing, such as fixed-size frames or a length prefix. Both server and client in the benchmark must use the same framing and the same rules for reading complete frames.

## 3. Separate warm-up, measurement, and setup

The JVM needs time to start up and optimize code. Measuring the very first operations can mix class loading, JIT compilation, initial allocations, and channel initialization costs into steady-state results.

A practical procedure:

1. Start the server and wait until the server binds successfully.
2. Create client channels and warm up using the exact same protocol, payloads, and code paths as the measurement.
3. Discard warm-up data from statistics.
4. Measure over a long enough window to avoid drawing conclusions from a brief burst.
5. Repeat multiple times or use multiple independent JVM forks.
6. Report machine configuration, JDK, operating system, and per-run results.

For CPU microbenchmarks, use JMH for controlled warm-up, measurement iterations, and forks. For end-to-end IPC, run client and server in two separate processes to include real OS scheduling and kernel IPC costs; you can coordinate them with a separate harness. Do not treat a JMH loop inside a single process as a complete measurement of communication between two processes.

Keep setup steps outside the measurement region if the goal is steady-state latency/throughput: do not create `SocketChannel`, open `Selector`, bind socket files, or allocate new buffers on every operation if production reuses them. If startup/connect latency is the metric of interest, build a separate benchmark for connection setup.

## 4. Measure RTT using a monotonic clock

`System.nanoTime()` is suitable for measuring durations within the same JVM because it is a monotonic clock. Do not use `System.currentTimeMillis()` to measure short latencies because system time can jump and its resolution is unsuitable.

The following example measures RTT of a fixed-size request/response on a connected blocking `SocketChannel`. The echo server must read the exact number of bytes of the frame and write back that exact number of bytes. Buffers are reused to avoid allocations on every operation:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.util.Arrays;

class RoundTripBenchmark {
    static long[] measure(
            SocketChannel channel,
            byte[] payload,
            int warmupOperations,
            int measuredOperations) throws IOException {

        ByteBuffer request = ByteBuffer.allocate(payload.length);
        ByteBuffer response = ByteBuffer.allocate(payload.length);

        for (int i = 0; i < warmupOperations; i++) {
            exchange(channel, request, response, payload);
        }

        long[] samples = new long[measuredOperations];
        for (int i = 0; i < measuredOperations; i++) {
            request.clear();
            request.put(payload).flip();
            response.clear();

            long start = System.nanoTime();
            writeFully(channel, request);
            readFully(channel, response);
            samples[i] = System.nanoTime() - start;
        }

        Arrays.sort(samples);
        return samples;
    }

    private static void exchange(
            SocketChannel channel,
            ByteBuffer request,
            ByteBuffer response,
            byte[] payload) throws IOException {

        request.clear();
        request.put(payload).flip();
        response.clear();
        writeFully(channel, request);
        readFully(channel, response);
    }

    private static void writeFully(SocketChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }

    private static void readFully(SocketChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            if (channel.read(buffer) < 0) {
                throw new EOFException("Peer closed connection mid-frame");
            }
        }
    }

    static long percentile(long[] sortedSamples, double percentile) {
        if (sortedSamples.length == 0 || percentile <= 0 || percentile > 1) {
            throw new IllegalArgumentException("Invalid percentile or samples");
        }
        int index = (int) Math.ceil(percentile * sortedSamples.length) - 1;
        return sortedSamples[index];
    }
}
```

After `measure()` returns the sorted array, you can report:

```java
long p50 = RoundTripBenchmark.percentile(samples, 0.50);
long p95 = RoundTripBenchmark.percentile(samples, 0.95);
long p99 = RoundTripBenchmark.percentile(samples, 0.99);
```

These values are in nanoseconds. When presenting to readers, convert to microseconds or milliseconds and explicitly state the unit. For very large sample counts, use a bounded-memory histogram such as HdrHistogram rather than retaining every latency sample in an array.

This snippet illustrates a single sequential client and fixed-size frames. The server must send a matching response for each request; do not use this code for protocols with variable-length frames without adding a length prefix and full-frame reading logic. For non-blocking channels, `read()` or `write()` can return `0`; in that case integrate with `Selector` rather than using this blocking loop.

## 5. Measure throughput separately from latency

In throughput benchmarks, measure completed operations over a time window. If each request has `payloadBytes` and each response has the same size, total two-way payload bytes are `2 * payloadBytes * completedOperations`. Clearly report whether only request bytes or both request and response bytes are counted.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

class ThroughputBenchmark {
    static void measure(
            SocketChannel channel,
            byte[] payload,
            int warmupOperations,
            long measurementNanos)
            throws IOException {
        if (payload.length == 0 || warmupOperations < 0 || measurementNanos <= 0) {
            throw new IllegalArgumentException("Invalid payload, warm-up, or measurement duration");
        }

        ByteBuffer request = ByteBuffer.allocate(payload.length);
        ByteBuffer response = ByteBuffer.allocate(payload.length);

        for (int i = 0; i < warmupOperations; i++) {
            exchange(channel, request, response, payload);
        }

        long start = System.nanoTime();
        long completedOperations = 0;

        while (System.nanoTime() - start < measurementNanos) {
            exchange(channel, request, response, payload);
            completedOperations++;
        }

        long elapsedNanos = System.nanoTime() - start;
        double seconds = elapsedNanos / 1_000_000_000.0;
        double operationsPerSecond = completedOperations / seconds;
        double payloadMiBPerSecond =
            (completedOperations * 2.0 * payload.length)
                / (1024.0 * 1024.0 * seconds);

        System.out.printf("ops/s=%.2f, payload MiB/s=%.2f%n",
            operationsPerSecond, payloadMiBPerSecond);
    }

    private static void exchange(
            SocketChannel channel,
            ByteBuffer request,
            ByteBuffer response,
            byte[] payload) throws IOException {
        request.clear();
        request.put(payload).flip();
        response.clear();
        writeFully(channel, request);
        readFully(channel, response);
    }

    private static void writeFully(SocketChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }

    private static void readFully(SocketChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            if (channel.read(buffer) < 0) {
                throw new EOFException("Peer closed connection mid-frame");
            }
        }
    }
}
```

The snippet above assumes `exchange()` reuses pre-allocated buffers and the server echoes a response of equal length. If the protocol uses headers, serialization, or compression, report payload bytes separately from wire/application bytes so they are not conflated.

Latency and throughput should have separate measurement runs or at least separate configurations. Recording timestamps per operation and storing samples incurs CPU, cache, and memory overhead; that overhead can reduce throughput. If both must be observed, use controlled histogram sampling and compare against a throughput run that does not record individual samples.

## 6. Read percentiles instead of only looking at averages

Averages can hide slow requests. For instance, most requests may have low latency while a few requests delayed by GC, CPU contention, or server queues drive p99 sharply higher.

- **p50:** latency of the request at the midpoint of the distribution; usually close to the typical experience.
- **p95:** 95% of requests complete no slower than this value.
- **p99:** reflects tail latency; useful for services with SLOs.
- **p99.9:** useful when sample counts are large enough and deep tail observation is required.
- **Max:** shows the slowest case in the sample, but is sensitive to outliers and run duration.

Do not compare p99 across two benchmarks if sample counts or measurement durations differ substantially. Run enough requests for percentiles to be meaningful, store histograms, and record sample counts. If the application has deadlines, report the deadline-miss rate alongside percentiles.

## 7. Closed-loop and open-loop give different perspectives

In a closed-loop benchmark, a client sends a request, waits for the response, and only then sends the next request. This is easy to implement and measures RTT, but the request rate drops automatically when the server slows down. It models a bounded-concurrency workload rather than a system receiving requests continuously at a fixed arrival rate.

In an open-loop benchmark, a load generator issues requests at a target rate independent of response times. This is useful for testing queueing and tail latency under rising load. However, you must bound queues and track dropped or queued requests on the client; if the load generator cannot keep up with the target rate, results become skewed.

When the server approaches saturation, record all of:

- Issued request rate.
- Completed request rate.
- Queued requests and dropped/rejected requests.
- Client queue wait time and post-send RTT.
- CPU, GC, and context switching over the same measurement window.

Measuring only closed-loop can make latency look better because clients throttle themselves when the server slows down. Measuring only open-loop without measuring queue delay can miss most of the time users actually wait.

## 8. Count application-layer copies

No standard Java API reports the exact total number of times bytes were copied inside the JVM, native socket provider, and kernel. You can count explicit copies in application code if all copy operations go through a controlled abstraction.

For example, with the absolute bulk `put` overload of `ByteBuffer` introduced in Java 16:

```java
import java.nio.ByteBuffer;
import java.util.concurrent.atomic.LongAdder;

class CopyMetrics {
    private final LongAdder copyCalls = new LongAdder();
    private final LongAdder copiedBytes = new LongAdder();

    void copy(
            ByteBuffer destination,
            int destinationIndex,
            ByteBuffer source,
            int sourceOffset,
            int length) {

        destination.put(destinationIndex, source, sourceOffset, length);
        copyCalls.increment();
        copiedBytes.add(length);
    }

    long copyCalls() {
        return copyCalls.sum();
    }

    long copiedBytes() {
        return copiedBytes.sum();
    }
}
```

These counters only count copies invoked via `CopyMetrics`; they do not see internal copies inside `SocketChannel.read()`/`write()`, the native provider, or kernel socket buffers. Report this as *application-visible copy count*, not the system's total memory copies.

Instrumentation adds per-operation overhead, especially when messages are very small. Run a diagnostic pass with counters to locate copy paths, then run a separate performance pass without counters to measure latency/throughput. Do not report numbers from the instrumented pass as final performance results.

## 9. Direct ByteBuffer does not mean zero-copy

`ByteBuffer.allocate()` creates a heap buffer; `ByteBuffer.allocateDirect()` requests a direct memory region better suited for certain native I/O operations. Direct buffers can help eliminate intermediate copies in some providers and workloads, but the Java API does not guarantee every `SocketChannel.read()` or `write()` is zero-copy.

When comparing heap and direct buffers:

1. Reuse buffers inside the measurement loop; do not include direct buffer allocation cost per message if production does not allocate per message.
2. Use the exact same sizes, framing, client count, and protocol.
3. Measure both throughput and latency; gains for large payloads may differ from small payloads.
4. Monitor allocation and GC for heap buffers.
5. Monitor direct memory management overhead and direct memory limits.
6. Test on each target OS/JDK because providers and native paths can differ.

Direct buffers generally cost more to allocate and reclaim than heap buffers. Do not allocate a new direct buffer per request; consider pooling or buffer reuse if benchmarks and memory ownership models show a benefit. Pools must be bounded and have clear buffer-return rules to avoid holding direct memory indefinitely.

## 10. Use profilers to find allocations and hidden costs

Explicit copy counts do not reflect total cost. Combine multiple observation sources:

| Tool/observation | Question to answer |
| --- | --- |
| Java Flight Recorder (JFR) | Are there allocation spikes, GC pauses, thread parks, or lock contention? |
| JMH with GC profiler | How many bytes are allocated per operation by an encode/decode or copy step? |
| CPU profiler | Is CPU time spent in serialization, buffer copying, syscall wrappers, or business logic? |
| OS profiler | Where are threads context switching, blocking, or burning kernel CPU? |
| Application counters | How many explicit copies occur and how many bytes does the application request to copy? |

JMH is well suited for isolating parts such as encode/decode, heap buffer copies, direct buffer copies, or `ByteBuffer` transformations. For microbenchmarks, use `@State`, warm-up, measurement iterations, and multiple forks; avoid benchmarking a method whose result the compiler can dead-code-eliminate because it is unused.

JFR and profilers also add overhead. Use them in separate diagnostic runs, or verify their overhead before enabling them in a final benchmark run. Do not infer exact kernel copy counts solely from JVM object allocation numbers.

## 11. Compare Unix-domain sockets with TCP loopback fairly

If the goal is deciding between Unix-domain sockets and TCP loopback, run both on the same machine with the exact same application, payloads, framing, serialization, and concurrency. The only change should be the transport and its required configuration.

| Factor | Unix-domain socket | TCP loopback |
| --- | --- | --- |
| Address | Pathname/Unix-domain address | Loopback IP and port |
| Scope | IPC on the same host | TCP over the loopback interface on the same host |
| Framing | Application-defined over stream channel | Application-defined over stream channel |
| Costs measured | Native path, permissions, IPC, and scheduling | TCP stack, loopback, and scheduling |
| Conclusion scope | Only the measured workload and OS/JDK | Only the measured workload and OS/JDK |

Keep identical:

- Same server/client code paths and same request-processing work.
- Same payload distribution, framing, client count, and run duration.
- Same blocking/non-blocking mode and buffer reuse strategy.
- Same JVM flags, heap, GC, CPU placement, and machine environment.
- Same timeout, queue, batching, and backpressure policies.

Do not compare Unix-domain sockets on one machine against TCP to another machine and attribute the difference to the transport. Likewise, do not compare UDS using direct buffers against TCP using heap buffers if the goal is to isolate the transport effect alone.

## 12. Control the environment and repeatability

IPC results are sensitive to OS, kernel, filesystem namespace, JDK build, CPU governor, background load, and containers. Record at least:

- JDK vendor/build version and JVM flags.
- OS, kernel version, CPU architecture, and CPU cores allocated to the process.
- Running natively or in a container; which filesystem hosts the socket pathname.
- Heap size, GC, direct memory configuration, and thread counts.
- Payload sizes, client count, operation count, warm-up, and measurement duration.
- Blocking vs. non-blocking, Selector vs. thread-per-connection.
- Heap/direct buffers, reused vs. allocated per operation.
- Iteration count, p50/p95/p99, throughput, and errors/drops.

Run multiple iterations under steady background load. If results fluctuate, report the distribution across runs rather than cherry-picking the best run. Do not run benchmarks concurrently with builds, heavy tests, or other CPU tasks on the same host when making fine-grained comparisons.

## 13. Read results and locate bottlenecks

Common symptoms:

| Observation | Possible cause | What to investigate |
| --- | --- | --- |
| Small payloads have high RTT | Per-message cost, syscalls, scheduling, or protocol overhead. | Reduce round-trips, batch sensibly, check thread wakeups. |
| Throughput rises then plateaus as clients increase | CPU, server workers, locks, or memory bandwidth became the bottleneck. | Profile CPU, queues, context switches, and locks. |
| p99 spikes while average stays steady | Queueing, GC pauses, contention, or client/server delayed by scheduler. | Inspect histograms, JFR, queue depth, and GC. |
| Direct buffers help only with large payloads | Setup/copy costs scale differently as payload size changes. | Measure across the actual payload distribution. |
| Low copy counter yet high CPU | Internal copies, encode/decode, syscalls, or business logic. | Use CPU profiler and OS profiler. |
| High throughput yet many request timeouts | Benchmark does not reflect SLO or queues are unbounded. | Measure open-loop, queue delay, drops, and deadline misses. |

Do not optimize copy counts just because the number looks big. One large sequential copy can be cheaper than many small scattered copies; cost also depends on cache, data size, allocations, and native paths. Use profilers and end-to-end measurements to identify which copies actually lie on the critical path.

## 14. Reproducible benchmark checklist

- [ ] Workload has realistic payload distribution and concurrency.
- [ ] Protocol framing matches production and handles partial reads/writes.
- [ ] Server/client run in two separate processes when measuring end-to-end IPC.
- [ ] Warm-up is separated from measurement.
- [ ] Latency uses `System.nanoTime()` and reports p50/p95/p99.
- [ ] Throughput counts completed operations and specifies how bytes/s are computed.
- [ ] Closed-loop/open-loop is chosen according to load target.
- [ ] Copy counters measure only application-layer copies and run separately to avoid overhead.
- [ ] Heap/direct buffers are compared under identical conditions.
- [ ] JFR/profilers are used to find hidden allocations and bottlenecks.
- [ ] TCP loopback baseline uses the same protocol and workload when comparison is needed.
- [ ] Record JDK, OS, kernel, CPU, JVM flags, and results from multiple runs.

## 15. Key takeaways

- Measure latency, throughput, byte throughput, copy count, and allocation rate as separate metrics.
- Use workloads representative of payloads, concurrency, request patterns, and backpressure.
- Warm up before measuring; separate setup/connect from steady-state unless setup is the target.
- Use `System.nanoTime()` for elapsed time and report percentiles instead of only averages.
- Handle partial reads/writes and framing; count completed operations rather than `write()` calls.
- Counting explicit application copies does not reveal all copies inside the JVM/kernel.
- Direct `ByteBuffer` does not guarantee zero-copy; benchmark on the real JDK and OS.
- Use JMH for microbenchmarks and a separate-process harness for end-to-end IPC.
- Compare TCP loopback fairly by keeping the workload and all other conditions identical.

Treat a benchmark as a measurement of a specific workload on a specific environment. Results are only meaningful when the protocol, payloads, concurrency, warm-up, statistics methodology, and environment are fully documented. Measure end-to-end to understand application experience, then use profilers and microbenchmarks to decide which parts are worth optimizing.

## References

- [SocketChannel – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [ByteBuffer – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java Flight Recorder – Java SE 16 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/16/troubleshoot/diagnostic-tools.html)
- [JMH: Java Microbenchmark Harness](https://github.com/openjdk/jmh)
- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
