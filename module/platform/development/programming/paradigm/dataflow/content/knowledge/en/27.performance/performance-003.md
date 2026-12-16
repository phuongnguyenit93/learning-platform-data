# Measuring Compute, Queueing, and Transfer Costs Separately

A dataflow pipeline can be slow for very different reasons. Transformations may burn CPU; packets may wait in queues; producers may block on full queues; or data may spend time serializing, traversing the network, or waiting for ACKs. If you only measure total time from source to sink, you know the pipeline is slow, but not which part creates the delay.

To optimize in the right place, split measurements into clearly bounded intervals: **compute time, admission/backpressure wait, queue residence time, and transfer time**. These intervals mean different things and must be measured with separate timestamps or metrics.

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. It explains how to define measurement points, use monotonic clocks, separate compute from queueing and transfer, measure queue wait/backpressure and serialization/network handoffs, analyze latency in parallel graphs, design benchmarks that isolate each cost, and reconcile them against end-to-end measurements. The Java 17 example uses a bounded connection to record admission wait and queue residence separately; JMH is used independently to measure pure computation.

## 1. Why Separate Cost Categories?

Consider a pipeline:

~~~mermaid
flowchart LR
    S["Source"] --> T["Serialize"]
    T --> Q1[["Input queue"]]
    Q1 --> C["Compute / transform"]
    C --> Q2[["Output queue"]]
    Q2 --> D["Deserialize / transfer"]
    D --> K["Sink"]
~~~

Total latency can be influenced by several parts:

| Cost | Question to Answer |
| --- | --- |
| Compute | How long does the component actually spend processing a packet? |
| Admission/backpressure | How long must the producer wait before the queue accepts the packet? |
| Queue residence | How long does the packet sit in the queue before the consumer takes it? |
| Transfer | How long do serialization, transport transmission, deserialization, or handoffs take? |
| Scheduling | How long does a worker take from becoming runnable to actually running? |
| Downstream wait | How long does a component wait on a database, HTTP service, broker, or sink? |

Lumping everything into a single measurement makes it easy to optimize the wrong thing:
- Fast compute but high queue wait: rewriting transformations helps little.
- Low queue wait but high transfer: inspect payloads, codecs, or networking.
- Producer blocked by full buffers: adding workers may not help if the sink is the bottleneck.
- Low throughput despite tiny compute: could be the scheduler, connection pool, or external dependency.

### 1.1. Define Scope Before Measuring

Every metric must specify:
- Start point.
- End point.
- Unit.
- Whether queueing, retries, serialization, or I/O are included.
- Whether it measures one packet, one batch, or the whole graph.
- Whether it measures wall-clock duration or CPU time.

For example, "processing time = 3 ms" is not clear enough. Specify "time from when the worker starts invoking the transformation until the transformation returns, excluding queue wait and network I/O."

## 2. Distinguishing Compute, Queueing, and Transfer

### 2.1. Compute Time

Compute time is the time a component spends executing processing logic. For a pure transformation, the interval is typically:

\[
T_{compute} = t_{transformEnd} - t_{transformStart}
\]

Examples:
- Validating an order.
- Mapping schemas.
- Computing aggregates.
- Parsing structures already in memory.
- Hashing or partitioning keys.

If the function performs I/O or waits on locks, its wall time includes that wait time. When you need actual CPU consumption, use CPU profiling or thread CPU time and separate blocking from compute.

### 2.2. Admission Wait and Backpressure Wait

Admission wait is the time a producer waits before a connection accepts the packet. With a bounded queue, this time can rise when the queue is full and the producer waits for consumers to drain items.

\[
T_{admission} = t_{accepted} - t_{publishAttempt}
\]

This represents backpressure pushing upstream toward the producer. It differs from queue residence: before a packet is admitted, it has not yet entered the queue.

### 2.3. Queue Residence Time

Queue residence is the time from when a packet is admitted into the queue until a consumer takes it out:

\[
T_{queue} = t_{dequeued} - t_{accepted}
\]

This interval reflects the packet waiting in the buffer plus part of consumer scheduling effects. It is not transformation processing time.

High queue residence can appear when:
- Arrival rate exceeds service rate over an interval.
- Consumer has too few workers.
- Consumer blocks on I/O.
- One key/partition runs hot.
- Large queue capacity allows backlogs to accumulate.
- Scheduler fails to supply workers promptly.

### 2.4. Transfer Time

Transfer time is the time to move data across a chosen boundary. Depending on the system, you can measure separately:
- Encode/serialization.
- Client-side send.
- Broker/network transit.
- Remote receive.
- Decode/deserialization.
- ACK/commit.

An in-JVM `BlockingQueue` primarily passes object references between threads. Queue residence is buffer wait time, not network transfer. If serialization happens before enqueuing, serialization is a separate compute/encoding cost; if the queue holds byte arrays, the queue still only holds buffer references.

For remote transports, define whether `send()` completes upon writing to a client buffer, socket acceptance of bytes, or remote ACK. Those three milestones mean different things.

## 3. Latency Models and the Critical Path

For a sequential path, if intervals are measured without overlap:

\[
T_{endToEnd} =
T_{transfer} + T_{queue} + T_{compute} + T_{other}
\]

Where `T_other` may include scheduling, downstream waits, retries, and commits.

Not every graph is sequential. When fanning out two parallel branches and joining, request latency is dominated by whichever branch finishes later:

~~~mermaid
flowchart TD
    A["Input accepted"] --> B["Fan-out"]
    B --> C["Branch A: queue + compute + transfer"]
    B --> D["Branch B: queue + compute + transfer"]
    C --> E["Join waits for both"]
    D --> E
    E --> F["Output"]
~~~

When two branches run in parallel:

\[
T_{join} \approx \max(T_{branchA}, T_{branchB}) + T_{joinStage}
\]

Summing the durations of both branches double-counts the time they execute concurrently. Therefore:
- Use the sum of stage durations to measure resource consumption.
- Use the critical path to explain end-to-end latency.
- Record trace spans per branch to see which branch slows down the join.

### 3.1. Do Not Sum Overlapping Metrics

For example, if a component holds a thread while waiting on a database:
- The component's wall time includes the database wait.
- The database span sits inside the component's wall time.
- Summing both numbers counts the database wait twice.

Represent parent/child spans or non-overlapping intervals. When reporting breakdowns, state clearly which metrics are inclusive durations and which are exclusive durations.

## 4. Choosing the Right Clock and Timestamps

### 4.1. Use System.nanoTime for Durations Within One JVM

`System.nanoTime()` is suitable for measuring elapsed durations because it is a monotonic clock, not wall-clock calendar time. Its return value is not a date/time timestamp and has no meaning when compared across two processes or two machines.

Example:

~~~java
long started = System.nanoTime();
transform(packet);
long elapsedNanos = System.nanoTime() - started;
~~~

Do not use `System.currentTimeMillis()` to measure short microsecond/millisecond durations because resolution and system clock adjustments can make measurements unreliable.

### 4.2. Do Not Pass nanoTime Across Machines

`nanoTime()` is only valid for subtracting two timestamps within the same clock domain/process. Do not send its value over the network and subtract it against `nanoTime()` on a receiving machine.

For distributed tracing:
- Each process measures span durations using its local monotonic clock.
- Trace context links spans via trace/span IDs.
- Wall-clock timestamps used for relative ordering across machines require clock synchronization and must account for clock skew.
- Do not infer exact network transit merely by subtracting two monotonic clocks from different hosts.

### 4.3. Place Timestamps at the Right Boundaries

A packet can carry measurement metadata:
- `createdAt`: when the source created the packet.
- `acceptedAt`: when the connection accepted the packet.
- `dequeuedAt`: when the consumer dequeued the packet.
- `computeStartedAt`: when transformation started.
- `computeFinishedAt`: when transformation finished.
- `transferStartedAt` / `transferFinishedAt`: per transport boundary.

Not every production packet needs to carry every timestamp. Sampling or tracing can limit overhead and metadata size.

## 5. Measuring Compute Independently

The goal is to measure transformation without pulling queues, serialization, or connectors into the measurement zone.

Procedure:
1. Prepare inputs before starting measurement.
2. Use the same schema and data distribution across runs.
3. Call the transformation directly.
4. Consume results to prevent dead-code elimination.
5. Run warm-up and multiple measurement iterations.
6. Measure allocations/GC separately if needed.

Example:

~~~java
long started = System.nanoTime();
OrderSummary summary = summarize(order, priceSnapshot);
long computeNanos = System.nanoTime() - started;
consume(summary);
~~~

If `summarize` calls a database or HTTP endpoint itself, the measurement is no longer compute-only. Preload dependencies and pass snapshots into the transformation.

### 5.1. Wall Time vs. CPU Time

Wall time measures elapsed time. CPU time measures how long the CPU actually ran the thread.

A transformation with 20 ms wall time but 2 ms CPU time may be waiting on locks, I/O, or the scheduler. For CPU-bound code, the two numbers are closer, though still affected by preemption and contention.

Use JFR/profilers or `ThreadMXBean` when analyzing CPU time. Do not call wall time CPU time.

### 5.2. Measure Allocations Alongside Compute

A function can be fast yet allocate many objects. High allocation rates raise GC pressure and can increase tail latency under load.

Track:
- Bytes allocated per operation.
- Objects allocated per packet.
- GC frequency and pauses.
- Retained objects after queues drain.

JMH's GC profiler or JFR can help. Do not infer allocations solely from elapsed time.

## 6. Measuring Admission Wait and Queue Residence Separately

A bounded connection has at least two distinct intervals:
1. Producer waiting for an empty slot.
2. Once admitted, the packet sitting in the queue until a consumer takes it.

If you only timestamp before `put()` and measure until `take()`, results mix both intervals. When the queue is full, `put()` blocks before the packet is actually enqueued; thus a timestamp before `put()` is not the exact accepted time.

### 6.1. Metrics to Record

| Metric | Measurement Points | Meaning |
| --- | --- | --- |
| Admission wait | Start publish → slot acquired and accepted | Backpressure pressure |
| Queue residence | Accepted → consumer dequeue | Time packet waits in queue |
| Queue depth | Snapshot over time | Number of queued packets |
| Queue bytes | Total size of queued packets | Memory pressure |
| Producer blocked time | Total time waiting for slots | Extent producer is throttled |
| Rejection/drop | When connection rejects/drops packet | Overload behavior |
| Dequeue rate | Packets consumer takes per second | Rate leaving queue |

### 6.2. Average Queue Depth and Little's Law

Under stable conditions, Little's Law:

\[
L = \lambda W
\]

For a queue:
- \(L\): average number of packets in the queue.
- \(\lambda\): average dequeue throughput.
- \(W\): average queue residence.

If a queue averages 400 packets and the consumer takes 2,000 packets/second, estimated average queue residence is about 0.2 seconds, provided the scope matches and the system is stable.

This is a useful cross-check. It does not replace histograms because averages can hide tails.

### 6.3. Measure Queue Bytes, Not Just Packet Count

If packets vary in size, queue depth does not accurately reflect memory. Track all of:
- Packet count.
- Total retained bytes.
- Median and P99 packet sizes.
- Packets dequeued but still in flight.
- Buffers held by retries or downstream callbacks.

## 7. Measuring Data Transfer Costs

Transfer can have multiple parts. Measure each part where boundaries allow:

| Cost | Start | End |
| --- | --- | --- |
| Serialization | Before encode | After bytes are produced |
| Client send | Before send/write call | When send API completes per contract |
| Network/remote processing | Per remote span or ACK | Per ACK semantics |
| Deserialization | Before decode | After object creation |
| Batch assembly | First packet enters batch | Batch ready to send |
| Copy/buffer | Before copy | After copy completes |

### 7.1. How Payload Size Affects Transfer

Larger payloads generally increase:
- Serialization/deserialization time.
- Bytes over the network.
- Memory copies and allocations.
- Buffer occupancy.
- Network congestion and queueing.

Measure across multiple payload sizes and distributions close to production. Measuring only a tiny packet can hide bottlenecks caused by large payloads.

### 7.2. Separate Client Send from Remote ACK

A `send()` API may merely place bytes into a client buffer. It does not necessarily mean the broker or remote service has received, processed, or committed the data.

Record explicitly:
- `send-call duration`.
- `remote-ack latency`.
- `commit latency` if applicable.
- Retry and timeout counts.

Do not name a metric `network_latency` generically if it actually measures only the duration of a client method call.

### 7.3. In-Process Handoff vs. Network Transfer

Within the same JVM, a queue may pass object references; there is no serialization/network byte transfer. If the runtime copies objects or encodes them into byte buffers, measure that copy/encode separately.

In distributed graphs, transfer may cross:
- Serialization.
- Socket/client buffers.
- Network.
- Broker/remote queues.
- Remote deserialization.
- ACK/commit.

Defining boundaries avoids counting queue residence inside transfer or double-counting send and ACK.

## 8. Designing Benchmarks to Isolate Each Cost

A useful benchmark isolates one variable per measurement run.

| Benchmark | Included in Scope | Intentionally Excluded |
| --- | --- | --- |
| Compute-only | Transformation and prepared inputs | Queues, network, DB |
| Queue-only | Publish/dequeue with no-op consumer | Business computation, serialization |
| Transfer-only | Codec and transport boundary | Unrelated business logic |
| Component | Adapter + operator + port handoff | Stages outside component |
| Pipeline | Multiple stages, queues, and schedulers | Production dependencies if unconfigured |
| End-to-end | Source to sink on real runtime | No costs excluded if targeting overall SLO |

### 8.1. Compute-Only

Use JMH with inputs prepared in `@Setup`, outputs consumed, and multiple JVM forks. Step up input sizes to inspect cost scaling with payload/record count.

### 8.2. Queue-Only

Use producers and consumers with a no-op transformation:
- Test different queue capacities.
- Test single-producer/single-consumer and multi-producer/consumer.
- Measure admission wait and queue residence.
- Measure queue depth and dequeue rate.
- Test intentionally slow consumers.

Do not use `Thread.sleep()` on the hot path to simulate every form of load if accurate timing is the goal; sleep has its own scheduler granularity and overhead. Controlled work or sink delays can be used as a separate stress scenario.

### 8.3. Transfer-Only

Use fixed payloads and the real codec/transport within the measured scope:
- Local encode/decode.
- Loopback network.
- Broker round trip.
- Remote service ACK.

Keep payload size and compression settings fixed during A/B comparisons. Changing codec, batch size, and connection pool together makes it hard to tell which factor caused a change.

### 8.4. End-to-End

Run the graph under representative workload and cross-check:
- End-to-end latency.
- Sum of compute durations per stage.
- Admission wait and queue residence per connection.
- Transfer spans.
- Throughput, errors, and resource usage.

Do not expect the sum of stage durations to always equal end-to-end latency; branches can run in parallel and spans can nest.

## 9. Controlling Variables and Building an Experiment Matrix

When comparing configurations, hold unrelated factors constant:
- Same build/commit and JDK.
- Same machine, CPU quota, and memory limit.
- Same payload distribution and key skew.
- Same arrival rate/load model.
- Same worker counts and connection pools, unless that is the variable under test.
- Same warm-up, measurement, and drain durations.

Example matrix:

| Run | Primary Change | Question |
| --- | --- | --- |
| A | Queue capacity 64 | Baseline |
| B | Queue capacity 256 | Does queue residence drop or does backlog simply grow? |
| C | Consumer workers 2 → 4 | Does dequeue rate increase? |
| D | Payload 1 KB → 32 KB | How much do transfer/serialization increase? |
| E | No-op transform | How large is the non-compute overhead? |
| F | CPU-heavy transform | At what load does compute become the bottleneck? |
| G | Slow sink | How do admission wait and queue residence change? |

Change only one primary factor per A/B pair. Afterward, test meaningful combinations to verify interactions.

### 9.1. Do Not Infer Costs by Uncontrolled Subtraction

For instance, subtracting a compute benchmark from end-to-end latency and calling the remainder queue cost is inaccurate if:
- The compute benchmark used different inputs.
- The pipeline has concurrency and branching.
- Cache/GC contention changed.
- Queue wait and transfer overlap.
- Retries or downstream I/O occurred.

Measure spans directly whenever possible; use subtraction only as an estimate with explicit assumptions.

## 10. Histograms, Percentiles, and Sampling

Average durations are insufficient for evaluating queueing and transfer. Record histograms for:
- Compute duration.
- Admission wait.
- Queue residence.
- Serialization duration.
- Send/ACK duration.
- End-to-end latency.

Report P50/P90/P95/P99 and max where appropriate. A queue can have a low median while P99 spikes severely when bursts or hot keys occur.

### 10.1. Sampling

Recording every packet can add heavy overhead and telemetry volume. You can:
- Record histogram aggregations for all operations.
- Sample traces for a fraction of packets.
- Always trace errors or latencies exceeding thresholds.
- Use consistent trace-ID sampling so all spans for a request stay together.

Do not use independent random sampling at each stage if you need to reconstruct a request's critical path.

### 10.2. Metric Cardinality

Do not use `orderId`, `eventId`, or packet IDs as metric labels. Labels with nearly unique values multiply time-series counts rapidly.

Use metrics keyed by finite-cardinality dimensions like component, port, queue, dependency, and outcome. Use traces/logs to look up a specific packet.

## 11. Java 17: Measuring Admission Wait and Queue Residence Separately

The example below builds a bounded connection. A Semaphore grants a slot permit to the producer beforehand, so `queue.add()` runs only when capacity is available. The accepted timestamp is captured right before adding to the queue; the consumer measures queue residence upon dequeue.

The connection records separately:
- Total time producers wait for slots (admission wait).
- Total time packets spend in the queue (queue residence).
- Published/dequeued packet counts.
- Queue depth at snapshot time.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public final class MeasuredConnection<T> {
    private record Envelope<T>(T value, long enqueuedAtNanos) {}

    public record Snapshot(
        long published,
        long consumed,
        long admissionWaitTotalNanos,
        long queueResidenceTotalNanos,
        long maxQueueResidenceNanos,
        int queueDepth
    ) {}

    private final ArrayBlockingQueue<Envelope<T>> queue;
    private final Semaphore availableSlots;

    private final LongAdder published = new LongAdder();
    private final LongAdder consumed = new LongAdder();
    private final LongAdder admissionWaitTotal = new LongAdder();
    private final LongAdder queueResidenceTotal = new LongAdder();
    private final LongAccumulator maxQueueResidence =
        new LongAccumulator(Long::max, 0);

    public MeasuredConnection(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        this.queue = new ArrayBlockingQueue<>(capacity);
        this.availableSlots = new Semaphore(capacity);
    }

    public void publish(T value) throws InterruptedException {
        long waitStarted = System.nanoTime();
        availableSlots.acquire();
        long admissionWait = System.nanoTime() - waitStarted;

        boolean inserted = false;
        try {
            long acceptedAt = System.nanoTime();

            // The semaphore reserves one queue slot before this add.
            // All queue access must go through this class.
            queue.add(new Envelope<>(value, acceptedAt));
            inserted = true;

            published.increment();
            admissionWaitTotal.add(admissionWait);
        } finally {
            if (!inserted) {
                availableSlots.release();
            }
        }
    }

    public T receive() throws InterruptedException {
        Envelope<T> envelope = queue.take();
        long dequeuedAt = System.nanoTime();

        availableSlots.release();

        long residence = dequeuedAt - envelope.enqueuedAtNanos();
        queueResidenceTotal.add(residence);
        maxQueueResidence.accumulate(residence);
        consumed.increment();

        return envelope.value();
    }

    public Snapshot snapshot() {
        return new Snapshot(
            published.sum(),
            consumed.sum(),
            admissionWaitTotal.sum(),
            queueResidenceTotal.sum(),
            maxQueueResidence.get(),
            queue.size()
        );
    }

    public static void main(String[] args) throws Exception {
        MeasuredConnection<Integer> connection =
            new MeasuredConnection<>(8);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 0; i < 100; i++) {
                    connection.publish(i);
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                for (int i = 0; i < 100; i++) {
                    connection.receive();
                    // Simulate work outside the queue measurement.
                    TimeUnit.MILLISECONDS.sleep(2);
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();

        System.out.println(connection.snapshot());
    }
}
~~~

### 11.1. Why Acquire a Semaphore Before queue.add?

If you only capture a timestamp before `queue.put()`, when the queue is full the producer blocks before the packet is admitted. The duration from that timestamp to `take()` conflates admission wait with queue residence.

In this example, the producer acquires a permit first. The permit represents an empty slot; after acquiring it, the producer inserts the packet into the queue. The consumer releases the permit immediately on dequeue. Consequently:
- Time waiting on `availableSlots.acquire()` is admission/backpressure wait.
- Time from `acceptedAt` to `dequeuedAt` is queue residence.

This invariant holds only when all producers and consumers access the queue via `MeasuredConnection`; do not expose the queue so external code can call `put`, `take`, or `add`.

### 11.2. Limitations of the Example Measurements

- `LongAdder` and `LongAccumulator` provide sums and max, not P95/P99. Production should use histograms such as Micrometer Timer or HdrHistogram.
- `queue.size()` is an instantaneous snapshot; it does not replace a queue depth histogram over time.
- The Semaphore and wrapper add overhead. Measure instrumentation overhead by comparing against an uninstrumented queue or using sampling.
- Queue residence ends at dequeue; post-dequeue processing belongs to compute/downstream wait.
- `main` uses sleep solely to create a slow consumer for demonstration, not as a formal benchmark.
- The example is an in-JVM queue and does not measure serialization or network transfer.

## 12. JMH: Measuring Pure Compute Cost Separately

JMH is suitable for compute-only benchmarks because it handles warm-up, measurement, forking, and result consumption. Inputs are prepared outside the measured region so the benchmark focuses on the transformation.

~~~java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Measurement;

@State(Scope.Thread)
@BenchmarkMode({Mode.AverageTime, Mode.SampleTime})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ComputeOnlyBenchmark {
    @Param({"128", "4096"})
    public int itemCount;

    private long[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new long[itemCount];

        for (int i = 0; i < itemCount; i++) {
            values[i] = (i * 31L) ^ (i % 17);
        }
    }

    @Benchmark
    public long calculateChecksum() {
        long result = 0;

        for (long value : values) {
            result = Long.rotateLeft(result, 1) ^ (value * 31L);
        }

        return result;
    }
}
~~~

JMH times `calculateChecksum()` over the prepared array. It does not measure queues, serialization, networking, or schedulers. `Mode.SampleTime` shows the sample latency distribution of the operation; multiple forks and interpreting results in the context of the benchmark environment are still necessary.

### 12.1. Keeping Scope Strictly Compute-Only

Do not include in the benchmark:
- `queue.put()` or `queue.take()`.
- `Thread.sleep()`.
- HTTP/database calls.
- Serialization if the goal is to measure transformation only.
- Fixture construction if the goal excludes that allocation.

If you want to measure serialization, write a separate codec benchmark. If you want to measure queueing, use a dedicated producer/consumer benchmark. Then re-measure the integrated pipeline to inspect interactions between parts.

## 13. Measuring Transfer and Serialization

Example instrumentation for a codec:

~~~java
long encodeStarted = System.nanoTime();
byte[] bytes = codec.encode(packet);
long encodeNanos = System.nanoTime() - encodeStarted;

long sendStarted = System.nanoTime();
transport.send(bytes);
long sendCallNanos = System.nanoTime() - sendStarted;

long decodeStarted = System.nanoTime();
Packet decoded = codec.decode(receivedBytes);
long decodeNanos = System.nanoTime() - decodeStarted;
~~~

Metric names should reflect their exact contracts:
- `encode_duration`.
- `transport_send_call_duration`.
- `remote_ack_duration`.
- `decode_duration`.
- `payload_bytes`.

If `transport.send()` merely enqueues into a client buffer, do not label that measurement remote delivery latency. To confirm remote receipt, measure the ACK or the corresponding span on the receiving side.

### 13.1. Measuring Network Round Trips

A round trip can include client send, remote queue, remote compute, response, and client receive. It is not pure network transit.

Use distributed tracing to separate client, broker, remote service, and response spans. Clock synchronization helps read cross-host timelines; individual span durations should still be computed using the monotonic clock on that host.

## 14. Reading Results and Locating Bottlenecks

| Observation | Possible Interpretation | Next Check |
| --- | --- | --- |
| High compute, low queue | Transformation/CPU is the bottleneck | JMH, JFR, allocation profile |
| High admission wait, high queue residence | Consumer does not free capacity fast enough | Dequeue rate, consumer workers, sink wait |
| High admission wait, low queue residence | Short bursts or producer slot contention; consumer drains fast when slots open | Arrival bursts, queue capacity, producer concurrency |
| High queue residence, low compute | Packets wait for workers/scheduler or consumer stalls before transform | Active threads, executor queue, blocked time |
| High transfer, low compute | Codec, payload, or network is the bottleneck | Encode/decode, bytes, send/ACK spans |
| Low queue, high end-to-end | Slowness in compute, transfer, downstream, or retries | Trace critical path |
| High P99, low P50 | Bursts, key skew, GC, locks, or downstream tails | Per-stage and per-partition histograms |
| Low CPU, high admission wait | Consumer may be waiting on I/O or pools | Pending connections, blocked threads, downstream latency |
| Queue bytes rising while packet count is flat | Payload size increasing or large packets held longer | Size distribution and retained bytes |

Do not conclude root causes from a single metric. Cross-check queue depth, throughput, latency histograms, resource usage, and traces over the same time window.

### 14.1. A Full Queue Does Not Always Mean Increase Capacity

Increasing capacity can:
- Absorb short bursts.
- Reduce producer blocking briefly.
- Increase memory and queue residence.
- Mask downstream overload for longer.

If completion rate stays below offered rate long-term, enlarging buffers only postpones overload. You must increase consumer capacity, reduce fan-out, throttle the source, or adjust admission policies.

### 14.2. Optimizing Along the Critical Path

For parallel graphs, find the branch governing join time. A branch with fast compute but long queue residence can still be the critical branch. Do not optimize branches that already finish early while another branch drives latency.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling the entire source-to-sink duration compute | Misdiagnosed CPU cost | Measure transformation span separately |
| Timestamping before `put()` and calling it queue residence | Conflates admission wait with queue wait | Record accepted time after slot acquisition |
| Calling `send()` duration network latency | Does not reflect remote receive/ACK | Define send completion and measure ACK separately |
| Using `currentTimeMillis()` for short durations | Resolution and clock adjustments introduce noise | Use `nanoTime()` within one process |
| Subtracting nanoTime across two hosts | Incompatible clock domains | Measure local spans and use distributed tracing |
| Reporting only averages | Hides tail latency | Use histograms and P95/P99 |
| Counting only packets in queue depth | Misses memory from large payloads | Measure queue bytes and size distributions |
| Summing durations of two parallel branches | Double-counts overlapping time | Analyze critical path via traces |
| Measuring compute with fixtures created inside the benchmark | Includes unintended setup/allocation | Prepare inputs in setup |
| Instrumenting every packet without measuring overhead | Metrics alter the workload | Sampling and overhead comparisons |
| Growing buffers to handle unbounded backlogs | Memory and latency continue climbing | Balance arrival/completion, admission control |
| Inferring end-to-end from no-op queues | Ignores serialization, I/O, and sink | Run separate pipeline benchmarks |

## 16. Checklist for Trustworthy Measurements

**Definitions and Boundaries**
1. Are compute start/end clear?
2. Is admission wait separated from queue residence?
3. Is queue accepted timestamp recorded after capacity is granted?
4. Does transfer distinguish encode, send, ACK, and decode?
5. Are wall time and CPU time distinguished?
6. Are inclusive/exclusive spans and critical path identified?

**Benchmark Design**
7. Does compute-only exclude queues/I/O from the measured region?
8. Does queue-only use a no-op consumer and separate admission/residence?
9. Does transfer-only have fixed payload sizes and clear boundaries?
10. Is the end-to-end workload representative of production?
11. Are warm-up, measurement, forks, and environment config specified?
12. Has instrumentation overhead been measured?

**Metrics**
13. Are throughput and offered rate captured?
14. Are P50/P95/P99 captured for each duration type?
15. Are queue depth, queue bytes, and producer blocked time captured?
16. Are payload bytes, encode/decode, and ACK captured?
17. Are CPU, allocation, GC, thread, and connection metrics captured?
18. Are traces available to identify the critical path in parallel graphs?

## 17. Self-Study Exercises

**Exercise 1 — Distinguishing queue waits.**

A producer calls `put()` at 10 ms; the queue is full so it waits until 30 ms to enqueue; the consumer dequeues at 45 ms. Approximately what are admission wait and queue residence?

*Hint:* Admission wait is about 20 ms; queue residence is about 15 ms. Timestamping from before `put()` to `take()` would lump them together into about 35 ms.

**Exercise 2 — Compute-only.**

A transformation calls HTTP to fetch prices and then computes a sum. What changes are needed to measure only the summation?

*Hint:* Preload prices before the benchmark and pass a snapshot into the summation function; measure HTTP separately.

**Exercise 3 — Transfer boundaries.**

`send()` returns after bytes are written into a client buffer. Can that duration be called remote delivery latency?

*Hint:* No. Measure ACK or remote receive spans according to transport semantics.

**Exercise 4 — Queue capacity.**

Queue depth grows continuously and completed throughput is lower than offered rate. Will increasing queue capacity solve the problem long-term?

*Hint:* No. It only postpones overload; you must balance source and consumer rates or increase actual processing capacity.

**Exercise 5 — Parallel branches.**

Branch A takes 20 ms, branch B takes 80 ms, then they join. Is join latency closer to the 100 ms sum or to the slowest branch?

*Hint:* Close to 80 ms plus join overhead and shared segments, assuming the two branches genuinely run in parallel.

**Exercise 6 — Clocks.**

Can you subtract `nanoTime()` on the source host from `nanoTime()` on the sink host to compute network latency?

*Hint:* No. Each host has its own monotonic clock domain; use distributed tracing and measure durations per host.

**Exercise 7 — Percentiles.**

Compute P50 is low, but queue residence P99 is very high. Where should you investigate first?

*Hint:* Arrival bursts, consumer scheduling, worker capacity, downstream blocking, and key skew.

**Exercise 8 — Instrumentation overhead.**

After adding timestamps to every packet, throughput drops 10%. Can the old and new results be compared directly?

*Hint:* No. Measure instrumentation overhead, use sampling or histogram aggregation, and record the exact observability configuration.

## Conclusion

To know where a dataflow pipeline is slow, measure compute, admission/backpressure wait, queue residence, and transfer separately. Record timestamps at the proper boundaries; use `System.nanoTime()` for intra-process durations; define explicitly whether `send()` completes at the local buffer, remote receipt, or ACK.

Compute-only benchmarks measure transformations, queue-only benchmarks measure admission and residence, transfer-only benchmarks measure codecs/transports, and end-to-end tests verify how costs interact in a real graph. For fan-outs and joins, use the critical path rather than summing parallel branch durations. Combine histograms, queue depth/bytes, throughput, resource metrics, and traces to optimize the true bottleneck without mistaking one layer's cost for another's.