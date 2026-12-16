# Using JMH for Local Computation and Load Tests for the Whole Pipeline

## 1. Two Levels of Performance Measurement

When optimizing a dataflow system, two distinct questions must be answered:

- How much time and resources does a single operation, operator, or code snippet consume inside the JVM?
- How much data per second does the whole pipeline handle, and at what latency, error rate, and resource usage under real load?

**JMH (Java Microbenchmark Harness)** measures local JVM computations under controlled conditions. JMH manages warm-up, measurement iterations, forks, threads, and result aggregation to eliminate common biases from hand-rolled timing loops.

**Load tests** apply load across the entire pipeline from source to sink to measure throughput, end-to-end latency, queues/lag, backpressure, errors, and resource consumption. They exercise operators, schedulers, channels, serialization, partitioning, state backends, checkpoints, networks, and external dependencies together.

JMH does not replace load testing, and load testing does not replace microbenchmarks. JMH reveals whether an operator is expensive. Load testing reveals whether that cost actually limits the pipeline in its deployment topology.

```mermaid
flowchart TD
    Q["Performance question"] --> M{"Scope?"}
    M -->|Local JVM operation| J["JMH microbenchmark"]
    M -->|End-to-end pipeline| L["Load test"]
    J --> R["Per-operation cost, allocation, GC"]
    L --> S["Throughput, p95/p99, lag, errors, resources"]
    R --> D["Locate expensive operator"]
    S --> D
    D --> O["Optimize and rerun both levels"]
```

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers the dataflow programming model—where dependencies are represented as graphs—along with pipeline design, stream composition, scheduling, backpressure, distributed execution, and implementations via CompletableFuture or Reactive Streams. This lesson guides using JMH for local work and designing load tests to evaluate the full graph under production-like conditions.

After this lesson, you will be able to:

- Pick the right scope for JMH vs. load tests.
- Write JMH benchmarks with state, parameters, setup, warm-up, measurement, and forks.
- Avoid dead-code elimination, constant folding, and benchmark harness overhead.
- Measure throughput, average time, sample time, allocations, and GC.
- Design open-loop and closed-loop load models.
- Measure offered/accepted/completed rates, p50/p95/p99, and coordinated omission.
- Locate saturation points, bottlenecks, backpressure, and partition skew.
- Build representative workloads, control concurrency, and cap in-flight requests.
- Establish repeatable benchmarking workflows and before/after optimization comparisons.

## 2. Picking the Right Tool for the Question

| Question | Appropriate Tool/Method | Scope of Conclusion |
|---|---|---|
| How much does transforming one record cost? | JMH | Cost of the function inside the JVM |
| Which parser is faster on representative payloads? | JMH | Parser comparison under benchmark conditions |
| How much allocation does a serializer produce? | JMH + GC profiler | Allocation/GC of that code snippet |
| How does batch size affect an operator? | JMH for operator; load test for pipeline | Local cost and integrated impact |
| What is the pipeline's max events/s? | End-to-end load test | System capacity in the test environment |
| At what load does p99 spike? | Open-loop load test + histogram | Tail latency by offered load |
| How does backpressure propagate? | Load test + runtime metrics | Graph and queue behavior |
| How does checkpointing affect throughput? | Load test with checkpoints and restore tests | Integrated operational cost |

### 2.1. Measure at the Right Boundaries

A JMH benchmark calling `operator.transform(event)` directly does not measure brokers, networks, queues, schedulers, or sinks. A load test measuring only an HTTP endpoint may miss processing and commit time inside the pipeline if responses return before sink completion.

Define exact start and end points:

- **Operator latency:** from when the operator receives input until it emits output.
- **Queue wait:** from when a record is enqueued until a consumer starts processing it.
- **Sink commit latency:** from when the sink starts writing until commit/ack.
- **End-to-end latency:** from when the source accepts an event until results confirm at the sink.

### 2.2. Do Not Use JMH to Simulate a Full Cluster

JMH executes benchmarks within a JVM and suits local workloads. It does not spin up broker clusters, network topologies, partition rebalances, or multi-process production setups. Use JMH for primitive operations; use load harnesses or integrated load tools to test the whole system.

## 3. How Does JMH Work?

JMH provides a harness executing benchmarks in structured iterations:

- **Trial:** one benchmark run with initialized state/parameters.
- **Warmup:** iterations allowing the JVM JIT to compile and stabilize code paths.
- **Measurement:** iterations recorded into final results.
- **Fork:** fresh JVM process to isolate profile/JIT state from prior runs.
- **Thread:** number of concurrent benchmark threads.

JMH manages lifecycles and timing instead of ad-hoc loops. Results still depend on hardware, JVM, GC, OS scheduling, and chosen workloads.

### 3.1. Warmup

Initial calls can run in the interpreter or unoptimized code. Warmup gives the JIT time to compile and optimize hot paths. Too short a warmup mixes compilation into results; overly long warmup wastes time without necessarily improving reliability.

### 3.2. Measurement

Measurement needs enough duration and iterations so results are not skewed by brief anomalies. Inspect dispersion across iterations and forks; if variance is high, diagnose the cause instead of simply adding more runs.

### 3.3. Fork

Forking launches a fresh JVM process. This reduces interference from prior benchmarks on JIT/profile state and prevents shared-state artifacts across runs. A single fork cannot establish stability; multiple forks are typically required.

### 3.4. Benchmark Modes

| Mode | Output | When to Use |
|---|---|---|
| `Throughput` | Operations/second | Measuring processing rate |
| `AverageTime` | Mean time per operation | Comparing single-operation cost |
| `SampleTime` | Sampled operation time distribution | Observing microbenchmark timing distributions |
| `SingleShotTime` | Duration of a single invocation | Timing one-off or intentional cold-path calls |

JMH's `SampleTime` does not substitute for end-to-end pipeline p99. It only reflects the benchmarked operation inside the harness; queues, networks, schedulers, and external dependencies are absent.

## 4. Common JVM Benchmarking Pitfalls

Hand-written microbenchmarks can look blazing fast while misrepresenting real code because the JVM optimizes expressions or eliminates unconsumed work.

### 4.1. Dead-Code Elimination

If a computation's result goes unused, the JIT may eliminate the computation entirely. Benchmarks must return results or pass them to `Blackhole`.

### 4.2. Constant Folding

If inputs and expressions are compile-time constants, the JIT can precompute or collapse entire expressions. Supply inputs via `@State`/`@Param` with representative data rather than literals.

### 4.3. Loop Hoisting and Unrolling

The JIT can hoist invariant calculations out of loops or unroll loops. A manual loop inside a benchmark method may measure loop optimizations rather than the target operation. Let JMH drive invocations instead of multiplying calls in manual loops.

### 4.4. Overly Tiny Benchmarks

When an operation takes only a few nanoseconds, timer/harness overhead, method dispatch, and OS noise can dominate. Benchmark at a meaningful granularity, inspect throughput across multiple forks, and avoid over-interpreting sub-nanosecond differences.

### 4.5. Unrepresentative Data

An empty payload, a single key, or a string permanently cached in memory can make parsers/lookups look orders of magnitude faster than production. Choose payload sizes, keys, schemas, and cache hit/miss ratios matching reality.

### 4.6. Ignoring Allocations

Two implementations can match in elapsed time while one allocates far more objects, driving GC and tail latency up under pipeline load. Use profilers to measure allocation rates and GC rather than looking only at ns/op.

## 5. Essential JMH Annotations

| Annotation | Role |
|---|---|
| `@Benchmark` | Marks a method to benchmark |
| `@State` | Declares state and sharing scope |
| `@Param` | Runs benchmark across multiple parameter values |
| `@Setup` | Prepares data/resources |
| `@TearDown` | Cleans up resources |
| `@BenchmarkMode` | Selects throughput/latency mode |
| `@OutputTimeUnit` | Reporting time unit |
| `@Warmup` | Configures warm-up iterations |
| `@Measurement` | Configures measurement iterations |
| `@Fork` | Number of JVM forks |
| `@Threads` | Number of benchmark threads |
| `@OperationsPerInvocation` | Declares one invocation represents multiple operations |

### 5.1. State Scope

- `Scope.Thread`: each benchmark thread gets its own state instance.
- `Scope.Benchmark`: all threads share one state instance.
- `Scope.Group`: state shared within a benchmark group.

Match scope to code semantics. If production contends on a shared map/queue while the benchmark uses `Scope.Thread`, results miss that contention.

### 5.2. Setup Level

`Level.Trial` runs once per trial; `Level.Iteration` runs before each iteration; `Level.Invocation` runs before each invocation. Setup closer to invocation risks leaking setup cost into measurements. Use invocation setup only when semantics strictly require per-call resets and you account for its overhead.

### 5.3. Blackhole

`Blackhole` consumes results so the compiler cannot optimize away work. When a benchmark method returns a value, JMH consumes the return value automatically; use Blackhole when consuming multiple intermediate results.

## 6. JMH Example: Benchmarking an Operator

The example below benchmarks transforming an event batch. `@Param` varies batch size; fixtures are built in trial setup so setup time stays out of the core operation.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(org.openjdk.jmh.annotations.Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class OperatorBenchmark {
    @Param({"128", "1024", "4096"})
    public int batchSize;

    private List<Event> input;
    private LocalOperator operator;

    @Setup(Level.Trial)
    public void setup() {
        input = new ArrayList<>(batchSize);
        for (int i = 0; i < batchSize; i++) {
            input.add(new Event(i, i * 17L, "type-" + (i % 4)));
        }
        operator = new LocalOperator();
    }

    @Benchmark
    public Result transformBatch() {
        return operator.transform(input);
    }

    @Benchmark
    public void transformEach(
            org.openjdk.jmh.infra.Blackhole blackhole) {
        for (Event event : input) {
            blackhole.consume(operator.transformOne(event));
        }
    }
}
```

`Event`, `LocalOperator`, and `Result` are application types. The example compares batch transformation against per-event transformation. `transformEach` explicitly consumes each result; `transformBatch` returns its result for JMH to consume. Ensure both methods implement equivalent semantics before comparing.

### 6.1. Do Not Build Fixtures Inside Benchmark Methods Unless Measuring That

To measure transforms, build batches in `@Setup(Level.Trial)`. To measure end-to-end parse + transform + allocation costs intentionally, write a dedicated benchmark. Never accidentally leak fixture setup into the target operation.

### 6.2. Shared-State Benchmarks

If an operator uses a shared cache or state, `Scope.Benchmark` with multiple threads may be needed to measure contention. Where state mutations make results order-dependent, reset or design inputs/operations so every invocation stays valid.

## 7. JMH Example: Serializers and Allocations

Serializer benchmarks should use representative payloads and measure both bytes produced and allocations.

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class SerializerBenchmark {
    @Param({"SMALL", "MEDIUM", "LARGE"})
    public String payloadClass;

    private Event event;
    private EventSerializer serializer;

    @Setup(Level.Trial)
    public void setup() {
        event = Fixtures.eventFor(payloadClass);
        serializer = new EventSerializer();
    }

    @Benchmark
    public byte[] serialize() {
        return serializer.serialize(event);
    }
}
```

If the serializer reuses an internal buffer or holds mutable state, the benchmark must mirror production lifecycle and thread-safety contracts. Never share one mutable serializer across threads unless production shares it identically.

### 7.1. GC Profiler

JMH includes a built-in profiler for per-operation allocations/GC:

```bash
java -jar target/benchmarks.jar SerializerBenchmark -prof gc
```

Profiler output reports metrics like bytes/op, allocation rate, and GC activity depending on JVM/profiler. Compare implementations on the same JVM, heap, GC, and payload.

### 7.2. Blackhole vs. Return Value

Avoid both returning a value and consuming the exact same value without reason. Pick one clean convention. Use Blackhole when consuming multiple intermediate values; return when producing a single final result.

## 8. Benchmark Modes, Parameters, and Confidence

### 8.1. Throughput

Throughput mode reports operations/second. For batched operations, one operation may represent a batch; document batch size when interpreting numbers. Never compare ops/s across differing batch sizes without converting to records/s.

### 8.2. AverageTime

AverageTime compares the average cost of an invocation. Averages do not reveal distributed tail latencies and exclude queueing outside the benchmark scope.

### 8.3. SampleTime

SampleTime samples invocation durations to inspect distributions. Sampling and the harness still add overhead; results are not equivalent to production end-to-end histograms.

### 8.4. Parameter Sweeps

Use `@Param` to vary batch size, payload class, compression level, or key distribution. Vary one factor per comparison when isolating root causes.

### 8.5. Forks and Confidence

Run multiple forks and inspect per-fork results and variance. If one fork diverges sharply, check CPU throttling, background processes, thermal throttling, GC, or JIT profiles. Never report a single mean without variance.

### 8.6. Benchmarking Methods Returning CompletableFuture

If a benchmark method merely invokes an API and returns a `CompletableFuture`, JMH times creating/obtaining the future and immediately ends the invocation; it does not wait for the asynchronous computation to complete. Calling `join()` inside the benchmark includes completion wait time, yet turns the benchmark into sequential waiting rather than modeling pipeline concurrency.

Clarify the question first:

- Cost of creating futures/composing stages: return the future and label the result submission/setup cost.
- Completion time of one isolated operation: wait on the future, documenting concurrency and executor explicitly.
- Throughput with many concurrent in-flight futures, queueing, and backpressure: use a load test or dedicated async harness with bounded concurrency.

Never call future-creation time operator completion latency.

## 9. Running JMH and Saving Results

In a Maven project configured with JMH dependencies and a shade plugin producing an executable benchmark JAR, run:

```bash
mvn clean verify
java -jar target/benchmarks.jar '.*OperatorBenchmark.*' -f 3 -wi 5 -i 8 -t 4 -prof gc -rf json -rff operator-results.json
```

Option meanings:

- `-f 3`: three JVM forks;
- `-wi 5`: five warm-up iterations;
- `-i 8`: eight measurement iterations;
- `-t 4`: four benchmark threads;
- `-prof gc`: collect allocation/GC telemetry;
- `-rf json -rff ...`: save JSON output for comparison.

These flags are starting points, not optimal defaults for all benchmarks. For CPU-bound benchmarks, match thread counts to allocated cores. For shared state, test both single-threaded and multi-threaded runs.

### 9.1. Recording Metadata

Every run should record:

- Git commit and benchmark version;
- Java vendor/version, JVM flags, and GC;
- CPU model, core count/quota, memory;
- OS, container limits, and CPU throttling;
- Benchmark parameters, forks, warm-up, measurement, and thread counts;
- Payload fixture/version;
- Raw results and profiler output.

### 9.2. Compare Under Identical Environments

Do not compare two commits if one ran on an idle laptop and the other ran inside a CPU-throttled container or under background load. Keep environments stable and repeat runs when deltas are near noise levels.

### 9.3. Benchmarks Do Not Verify Correctness

Benchmarks must verify output correctness externally or in setup/test fixtures. If an implementation runs faster by skipping validation, dropping records, or altering semantics, it is not a valid optimization.

## 10. Designing Workloads for the Whole Pipeline

Load tests must reflect real data and usage patterns:

- Event sizes and schema distributions;
- Key cardinality and hot-key ratios;
- Partition counts and input distributions;
- Batch sizes and flush intervals;
- Fan-out/fan-in topology;
- State sizes, TTLs, windows, and timers;
- Serialization/compression;
- Checkpoint intervals and backends;
- Dependency latencies/errors/rate limits;
- Sink commit behaviors.

### 10.1. Open-Loop Load

Open-loop generators emit requests/events at a target rate independent of response times. For instance, sending 5,000 events/s whether the pipeline takes 100 ms or 2 seconds to respond.

The advantage is seeing how the system behaves as offered load climbs. It suits finding saturation points and tail latencies. Generators must track actual send schedules; if the generator falls behind, lower actual offered rates skew results.

### 10.2. Closed-Loop Load

Closed-loop clients send the next request only after the previous finishes or a concurrency slot opens. As the system slows, emission rates drop automatically. This models response-bound clients, yet masks saturation because offered load drops right when latency rises.

### 10.3. Choosing Load Models from Reality

| Real-World Workload | Load Model to Consider |
|---|---|
| Event source emitting at steady rate | Open-loop |
| API client waiting for response before next send | Closed-loop |
| Multiple clients with bounded in-flight counts | Closed-loop with fixed concurrency |
| Broker accepting events while consumer lags | Open-loop producer + lag measurement |
| Traffic with bursts and quiet intervals | Arrival-rate profile with bursts |

Run both when studying both arrival patterns and concurrency impacts.

### 10.4. Choosing Load Generators

- For HTTP-ingesting pipelines, tools like k6, Gatling, or JMeter work well; verify responses count as completed only at the right business boundary.
- For broker-ingesting pipelines, use producer harnesses or load generators speaking the source's protocol, tracking offered rate, broker acknowledgements, consumer lag, and sink completion.
- For multi-worker pipelines, match production topology and partition counts; calling an operator directly in-process fails to represent network shuffles or remote state.

Load tools need sufficient CPU/network headroom to generate target load. Multiple generator nodes can be used, provided offered rates, schedule delays, and latencies are aggregated across all nodes.

## 11. Coordinated Omission and Latency Measurement

A closed-loop load generator can miss intervals when requests should have been sent but were withheld waiting on earlier requests. This phenomenon is **coordinated omission**.

For instance, a generator intends to emit an event every 10 ms. One request takes 2 seconds; if the generator waits for that request before sending the next, that 2-second gap produces zero new latency samples. A histogram containing only actually sent requests underestimates tail latency under a fixed arrival rate.

### 11.1. Open-Loop and Scheduled Times

In open-loop testing, log both scheduled send time and actual send time. Generator delay reveals whether the load tool keeps pace with its schedule. If the generator lags, results do not represent the requested offered load.

### 11.2. Corrected Histograms

Some histograms/load tools support coordinated-omission correction when expected intervals are known. Document explicitly whether histograms are corrected or uncorrected; never mix corrected and uncorrected metrics as identical.

### 11.3. Measuring End-to-End

Capture timestamps at source acceptance and confirm at sink commit/ack. Within the same process, use `System.nanoTime()` for elapsed time. Never subtract `nanoTime()` values across two different machines because clocks belong to separate JVM/host domains. For distributed traces, rely on span durations and clock synchronization per the tracing system.

### 11.4. Percentiles

Track p50, p90, p95, p99, and p99.9 when sample counts justify it. Never average p99 values across multiple instances to derive a system-wide p99; merge histograms or aggregate raw samples properly.

## 12. Throughput, Latency, and Little's Law

Read three rates together:

- **Offered rate:** events/s the generator intends to send.
- **Accepted rate:** events/s the source/pipeline admits.
- **Completed/committed rate:** events/s the sink confirms.

If offered rate exceeds completed rate persistently, backlogs grow. If accepted rate trails offered rate, the source or admission control is rejecting or pausing.

Little's Law:

\[
L=\lambda W
\]

Where L is average in-flight work, λ is average throughput, and W is average residence time, measured over matching boundaries in a stable system.

Example: a pipeline completes 2,000 events/s with an average of 4,000 events inside the system:

\[
W=\frac{L}{\lambda}=\frac{4,000}{2,000}=2\ seconds
\]

If queues grow continuously, do not use this snapshot to claim steady latency. Inspect queue trends, oldest event age, and input/output rate gaps.

### 12.1. Queueing and Service Time

End-to-end latency spans queue wait, processing, network, retries, and commits. An operator with a 5 ms service time can still suffer 500 ms latency when queue waits are large.

### 12.2. Throughput Cannot Be Separated from Semantics

Higher throughput achieved by dropping records, skipping validation, or weakening durability is invalid. Always verify completed outputs, duplicate/missing counts, and business invariants alongside performance.

## 13. Finding the Saturation Point and Capacity Knee

The saturation point is the region where increasing offered load no longer yields proportional completed throughput; queues and latencies typically climb rapidly.

Signs:

- Completed throughput begins plateauing;
- p95/p99 climbs steeply;
- Queue depth, lag, or in-flight counts grow continuously;
- CPU, disk, network, connection pools, or a partition nears limits;
- Errors, timeouts, retries, or rejected requests climb.

### 13.1. Capacity Knee

The capacity knee is where latency costs rise sharply per unit of added throughput. Choose a sustainable operating point below the knee with headroom for bursts, checkpoints, and dependency slowdowns.

### 13.2. Do Not Treat Maximum Throughput as Operating Capacity

Maximum throughput may occur alongside terrible p99, unstable queues, or SLO-breaching error rates. Operating capacity is the highest throughput that still satisfies all latency, error, durability, and resource constraints.

### 13.3. Locating Bottlenecks Stage by Stage

When end-to-end throughput plateaus, drill down into:

- Source fetch/producer rates;
- Operator input/output rates;
- Queue depth/age and backpressure;
- Per-partition lag/skew;
- Sink commit rates;
- CPU/GC/network/disk;
- External dependency latencies and quotas.

A single hot partition can cap the whole graph even when aggregate CPU has headroom.

## 14. Backpressure, Queues, and In-Flight Bounds

Load tests must verify how the system reacts when producers outpace consumers.

### 14.1. Bounded Queues

Unbounded queues can make short tests look like high throughput while backlogs and memory grow without bound. Use bounded queues, track rejects/pauses/spills, and measure queue age.

### 14.2. In-Flight Limits

Cap in-flight requests/events to protect downstream. Too low a limit underutilizes concurrency; too high increases memory, contention, and timeouts.

### 14.3. Backpressure Signals

Measure source pause duration, blocked submit time, requested demand, rejected counts, and queue occupancy. Do not inspect CPU alone to declare a pipeline healthy.

### 14.4. Retries in Load Tests

Retries cause load amplification. Log offered logical event rate separately from physical attempt rate. If 1,000 events/s generate 3,000 attempts/s, check whether retries are overloading the sink further.

## 15. Phases of a Load Test

Full-pipeline tests should run in distinct phases:

1. **Smoke:** light load confirming graph, sources, sinks, and telemetry work.
2. **Warm-up:** settles caches/JIT/connection pools and state backends.
3. **Ramp-up:** steps load up gradually to observe queues, latencies, and resources.
4. **Steady state:** holds target load long enough to measure stability.
5. **Stress:** pushes past capacity in a controlled way to map saturation and failure behavior.
6. **Spike:** sharp load surge measuring burst response.
7. **Soak:** prolonged load detecting leaks, state growth, compaction, and checkpoint degradation.
8. **Recovery:** drops load or restores dependencies, measuring backlog drain and return to normal.

Never merge all phases into one aggregate average throughput figure.

### 15.1. Ramp-Up

Step arrival rates across stabilized plateaus, e.g., 25%, 50%, 75%, 90%, 100%, 110% of target load. At each step record throughput, latency percentiles, queues, and resources.

### 15.2. Steady-State Duration

Run long enough to observe checkpoints, GC, periodic flushes, and workload cycles. A 30-second test misses state growth or long checkpoint intervals.

### 15.3. Soak Testing

Soak tests detect memory leaks, thread/connection leaks, timer accumulation, state growth, compaction backlogs, and time-based degradation. Compare start vs. end metrics at identical load.

### 15.4. Recovery Testing

After building a backlog, lower or pause input per scenario, restore dependencies, and measure drain speed. When live input continues arriving, only spare capacity governs how fast backlogs clear.

## 16. Test Data and Environment Design

Representative workloads matter just as much as request counts.

### 16.1. Event Distribution

Keep realistic:

- Payload size distributions;
- Schema/version distributions;
- Key cardinality and hot-key ratios;
- Event types and validation outcomes;
- Event-time disorder and late events;
- Duplicate/retry ratios;
- Partition counts and routing keys.

### 16.2. State and Checkpoints

If production maintains keyed state, tests need realistic state sizes. Empty state makes operators artificially fast and misrepresents snapshot/restore costs. Enable checkpoints at target settings; measure checkpoint durations, state bytes, storage I/O, and p99.

### 16.3. Dependencies

Use real staging services or simulated dependencies with realistic latency/error distributions. Zero-latency mocks fail to model quotas, connection pools, or real database tail latency.

### 16.4. Environment and Resources

Record CPU quotas, memory limits, disk classes, networking, JVM flags, GC, worker counts, and partition counts. Throttled containers behave very differently from bare-metal hosts.

### 16.5. Isolation and Safety

Run heavy load in isolated test/staging environments. Use synthetic or approved data; avoid side effects on real customers. Configure circuit-breaker stop conditions if error rates, queues, memory, or dependency usage exceed safe limits.

## 17. Java 17: Bounded Open-Loop Load Generator

The following example emits events at a fixed period, bounds in-flight events with a Semaphore, and times from submit to completion. `PipelineClient`, `Event`, and `LoadMetrics` are test-harness abstractions.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

interface PipelineClient {
    CompletableFuture<Void> submit(Event event);
}

interface LoadMetrics {
    void offered();
    void accepted();
    void rejectedAtGenerator();
    void generationFailed(Throwable error);
    void completed(long latencyNanos);
    void failed(long latencyNanos, Throwable error);
    void generatorDelay(long delayNanos);
}

final class OpenLoopLoad {
    private final PipelineClient pipeline;
    private final LoadMetrics metrics;
    private final ScheduledExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final Semaphore inFlightLimit;
    private final AtomicLong sequence = new AtomicLong();

    OpenLoopLoad(
            PipelineClient pipeline,
            LoadMetrics metrics,
            int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException(
                    "maxInFlight must be positive");
        }
        this.pipeline = pipeline;
        this.metrics = metrics;
        this.inFlightLimit = new Semaphore(maxInFlight);
    }

    void start(long eventsPerSecond) {
        if (eventsPerSecond <= 0) {
            throw new IllegalArgumentException(
                    "eventsPerSecond must be positive");
        }
        long periodNanos =
                TimeUnit.SECONDS.toNanos(1) / eventsPerSecond;
        if (periodNanos == 0) {
            throw new IllegalArgumentException(
                    "eventsPerSecond is too large");
        }
        long scheduleStart = System.nanoTime();

        scheduler.scheduleAtFixedRate(() -> {
            long id = sequence.getAndIncrement();
            long plannedAt =
                    scheduleStart + id * periodNanos;
            long now = System.nanoTime();
            metrics.generatorDelay(Math.max(0L, now - plannedAt));
            metrics.offered();

            if (!inFlightLimit.tryAcquire()) {
                metrics.rejectedAtGenerator();
                return;
            }

            Event event;
            try {
                event = Event.synthetic(id);
            } catch (RuntimeException generationFailure) {
                inFlightLimit.release();
                metrics.generationFailed(generationFailure);
                return;
            }

            long sentAt = System.nanoTime();
            try {
                CompletableFuture<Void> completion = pipeline.submit(event);
                metrics.accepted();
                completion.whenComplete((ignored, error) -> {
                    long latency = System.nanoTime() - sentAt;
                    try {
                        if (error == null) {
                            metrics.completed(latency);
                        } else {
                            metrics.failed(latency, error);
                        }
                    } finally {
                        inFlightLimit.release();
                    }
                });
            } catch (RuntimeException submitFailure) {
                inFlightLimit.release();
                metrics.failed(
                        System.nanoTime() - sentAt, submitFailure);
            }
        }, 0, periodNanos, TimeUnit.NANOSECONDS);
    }

    void stop() {
        scheduler.shutdown();
    }
}
```

The example uses a single scheduler thread to emit ticks without awaiting future completions. If the generator lacks CPU, `generatorDelay` climbs and actual offered rate misses the target, invalidating load test conclusions. Production generators must also guard against arithmetic overflow on planned timestamps and track missed ticks.

Metrics adapters here must be non-blocking and never throw into the scheduler thread. Blocking inside a metrics exporter slows the load generator itself and distorts offered rates.

### 17.1. Why Bound In-Flight Operations?

When the pipeline stalls, pending futures can grow without bound. A Semaphore establishes an explicit limit; once exhausted, the generator records rejected-at-generator rather than hoarding events in memory.

### 17.2. Latency Meaning in This Example

Latency measures from client submission until future completion. Call it end-to-end latency only if `submit`'s contract completes after sink commit/ack. If the future merely signals successful enqueuing, it measures enqueue latency.

### 17.3. Stopping Tests and Draining

`shutdown()` stops the scheduler while pending futures keep running. Real harnesses should await in-flight counts reaching zero up to a deadline, then close pipeline clients and log incomplete events. Do not call shutdownNow if measuring graceful drain.

## 18. Interpreting Results and Locating Bottlenecks

### 18.1. Minimum Metric Suite

| Group | Metrics |
|---|---|
| Load generator | Target/offered rate, actual scheduled rate, generator delay, rejected |
| Pipeline | Accepted, completed/committed, throughput |
| Latency | p50, p95, p99, max, queue wait, end-to-end |
| Flow control | In-flight, queue depth/age, backpressure time, dropped |
| Reliability | Errors, retries, timeouts, duplicates, missing |
| Runtime | CPU, memory, GC, threads, executor queues |
| Distributed | Per-partition rate/lag/skew, network, rebalances |
| Storage | State size, checkpoint duration/age, read/write latency |
| Sink/dependency | Commit latency, connection pools, quotas, error rates |

### 18.2. Input Exceeds Output

If input/accepted rate exceeds completed rate, backlogs grow. Check queues, consumer lag, and output stages. If offered is high while accepted is low, check source throttling, admission control, or generator rejections.

### 18.3. Latency Rises Before Throughput Plateaus

This typically signals rising queueing. Sustainable capacity may sit below the peak throughput measured over a short burst.

### 18.4. Low CPU with Low Throughput

The pipeline may be waiting on I/O, locks, networking, dependencies, partitions, or sources. Inspect thread states, queue wait, connection pools, and per-stage traces.

### 18.5. High CPU and High Allocations

Inspect serialization, object churn, GC, parsing, and operator compute. JMH isolates suspect operations; load tests confirm whether optimizing them helps the full pipeline.

## 19. Combining JMH and Load Testing in an Optimization Loop

Coordinated workflow:

1. Load tests reveal pipeline p99 spikes once offered rate crosses a threshold.
2. Metrics/traces indicate the parsing operator dominates processing time.
3. JMH benchmarks the parser across small/medium/large payloads and candidate implementations.
4. GC profiling confirms the new implementation reduces allocated bytes/op.
5. Update the parser in the pipeline.
6. Re-run the load test with identical arrival profile, key distribution, state, and hardware.
7. Verify throughput, p99, errors, queues, GC, and output correctness.

If JMH shows speedup while load tests do not improve, parsing may not be the main bottleneck, or network/queues/sink dominate end-to-end cost.

### 19.1. Amdahl's Law

If the optimized code accounts for only a small slice of total latency, end-to-end speedup is bounded. For example, a parsing operator consuming 10% of total time sped up 2x:

\[
Speedup=\frac{1}{(1-0.1)+\frac{0.1}{2}}
=\frac{1}{0.95}\approx1.053
\]

The overall pipeline speeds up by only about 5.3% under this simple model. That is why profiling and load testing are needed to target high-impact bottlenecks.

### 19.2. Do Not Optimize Non-SLO Metrics

Cutting JMH ns/op by 20% helps locally, yet without improving end-to-end p99, throughput, or errors, production benefit remains unproven. Conversely, optimizing queueing or partitioning can dramatically improve pipelines without showing up in JMH.

## 20. Benchmark and Load Test Checklist

Before running:

- [ ] Defined the question and success metrics.
- [ ] Defined operation or end-to-end completion boundaries.
- [ ] Selected JMH or load test, or both in sequence.
- [ ] Controlled JVM, hardware, CPU quotas, GC, and dependencies.
- [ ] Selected representative payload/key/state distributions.
- [ ] Specified open-loop/closed-loop and target arrival rates.
- [ ] Enforced max in-flight, queue bounds, and stop conditions.
- [ ] Enabled metrics, traces, logs, and recorded graph/config versions.
- [ ] Scheduled appropriate smoke/warm-up/ramp/steady-state/stress/soak/recovery phases.
- [ ] Monitored generator lag to ensure the load tool is not the bottleneck.
- [ ] Measured p50/p95/p99, offered/accepted/completed rates, backlogs, and resources.
- [ ] Checked missing/duplicate events and business correctness.
- [ ] Saved raw results, metadata, and run commands for reproducibility.

## 21. Self-Practice Exercises

**Exercise 1 — Tool selection.** You want to compare two JVM event serialization functions. Which tool should you use and why?

**Exercise 2 — Dead-code elimination.** A JMH benchmark calls `operator.transform(event)` and discards the return value. Why might measurements be wrong? How do you fix it?

**Exercise 3 — Warm-up and forks.** Why are warm-up and multiple forks needed rather than one long loop inside a single JVM?

**Exercise 4 — Batch throughput.** JMH reports 2,000 operations/s, where each operation transforms a 500-record batch. What is the equivalent records/s throughput?

**Exercise 5 — Open-loop vs. closed-loop.** When locating the saturation point at a fixed arrival rate, why is open-loop usually more appropriate?

**Exercise 6 — Coordinated omission.** A client sends a new request only after the previous finishes. One 3-second slow request hides what information in latency reports?

**Exercise 7 — Little's Law.** A stable pipeline completes 1,500 events/s with 3,000 in-flight events on average. Estimate average residence time.

**Exercise 8 — Capacity knee.** Increasing offered rate from 8,000 to 9,000 events/s lifts completed throughput by only 1%, while p99 jumps 4x and queues grow continuously. What do you conclude?

**Exercise 9 — Generator overload.** A load generator shows surging `generatorDelay` and actual offered rate below target. Can results prove pipeline capacity? What should be done?

**Exercise 10 — Combining both levels.** Load tests pinpoint the JSON parsing operator as the bottleneck. Design a JMH benchmark and describe how to verify the optimization in the pipeline.

### Suggested Answers

- **Exercise 1:** JMH, because you need to measure JVM operation costs with controlled warm-up, measurement, and forks.
- **Exercise 2:** The JIT may eliminate computations producing no observable result. Return the value or consume it with Blackhole.
- **Exercise 3:** Warm-up lets the JIT optimize hot paths; forks create fresh JVM processes, isolating profile/JIT effects from earlier runs.
- **Exercise 4:** 2,000 × 500 = 1,000,000 records/s, assuming every invocation processes all 500 records without filtering.
- **Exercise 5:** Open-loop keeps arrival rates independent of response times, exposing queue/latency growth when the system falls behind load.
- **Exercise 6:** Arrivals that should have occurred during the stall were never dispatched or timed; tail latency under fixed offered load can be underestimated.
- **Exercise 7:** W = L/λ = 3,000/1,500 = 2 seconds, over matching measurement boundaries in a stable system.
- **Exercise 8:** The system has reached/passed its capacity knee; do not treat 9,000 events/s as sustainable capacity if p99 and backlogs violate SLOs.
- **Exercise 9:** No. The generator is the bottleneck, so actual offered load fell short of target. Optimize/scale generators or distribute load agents, then confirm actual scheduled rates.
- **Exercise 10:** Use JMH with representative payload size/schema distributions, `@State`, `@Param`, warm-up/forks, return/Blackhole, and GC profiling. After optimizing, re-run the load test on identical workload/hardware and compare throughput, p99, allocations/GC, queues, errors, and correctness.

## 22. Summary

JMH and load tests answer different questions at different levels. JMH measures local JVM computations using a harness managing warm-up, measurement, forks, state, and result consumption; load tests measure the entire pipeline under realistic arrival patterns and concurrency, covering queues, backpressure, partitioning, state, checkpoints, networks, and sinks.

In **DATAFLOW_PROGRAMMING**, start from SLOs and clear measurement boundaries. Use JMH to isolate suspect operators/serializers while avoiding dead-code elimination and constant folding, documenting payloads/parameters and profiler data. Run load tests with representative workloads, suitable open-loop or closed-loop models, in-flight bounds, latency percentiles, and offered/accepted/completed rates. Locate the capacity knee under latency/error/resource constraints; verify generators are not bottlenecked and outputs remain valid. Declare an optimization successful only when both JMH gains and end-to-end impact are verified under reproducible conditions.