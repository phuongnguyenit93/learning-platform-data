# Measuring the Same Problem Across Sequential, Parallel, and Streaming Execution

> **Project Goal:** Build three ways to process the same set of payment events: sequential, parallel with CompletableFuture, and streaming with Flow/SubmissionPublisher. All three share the same transformation and per-device aggregation, and must produce identical results. You will measure execution time, throughput, queues/backpressure, and resources; explain why streaming does not imply parallelism; and establish a fair comparison across the three models.

This hands-on exercise belongs to the **Hands-on Projects** chapter of the **DATAFLOW_PROGRAMMING** module. The module studies the dataflow programming paradigm, where dependencies are expressed as graphs; covers pipeline design, stream composition, scheduling, backpressure, distributed processing, and implementations using CompletableFuture or Reactive Streams. This project uses a reproducible workload to compare three execution models, emphasizing that correctness is mandatory before drawing performance conclusions.

## 1. Problem Context

A system receives payment events from many devices. Each event contains:
- Unique ID.
- Device ID.
- Integer measurement or payment value.

The pipeline must normalize values and then aggregate per device:
- Event count.
- Sum of normalized values.
- Deterministic checksum for reconciliation.

The same input dataset will be processed in three ways:

1. **Sequential:** one thread iterates through the entire input and updates local aggregates.
2. **Parallel:** splits input into chunks; CompletableFutures process chunks independently on a fixed thread pool; partial results are merged.
3. **Streaming:** SubmissionPublisher emits individual events; Subscriber demands batches via Flow.Subscription.request(n), processes them, and updates aggregates.

~~~mermaid
flowchart TD
    I["Same immutable input dataset"] --> S["Sequential loop"]
    I --> P["Parallel chunks"]
    I --> R["Streaming Publisher"]
    P --> F["CompletableFuture tasks"]
    F --> M["Merge partial aggregates"]
    R --> Q["Bounded publisher buffer"]
    Q --> D["Subscriber demand"]
    S --> O["Aggregate by device"]
    M --> O
    D --> O
    O --> V["Compare exact results"]
    V --> B["Benchmark and resource metrics"]
~~~

### Learning Objectives

After this project, you can:

1. Define a deterministic workload shared across multiple execution models.
2. Build a sequential baseline as a correctness and performance reference.
3. Split a workload into chunks and process them in parallel with CompletableFuture.
4. Merge partial aggregates using an associative and commutative merge operation.
5. Build a streaming publisher/subscriber with bounded buffers and demand.
6. Distinguish streaming, asynchronous execution, concurrency, and parallelism.
7. Measure elapsed time, throughput, latency, and resource usage.
8. Verify outputs, duplicates, errors, and backpressure limits.
9. Write a benchmark report stating workload, configuration, and limitations clearly.

## 2. Shared Processing Contract

For a meaningful comparison, all three implementations must share the exact same:
- Input list, without regenerating data inside the timed region.
- Normalization algorithm.
- Aggregation formula.
- Device count and key distribution.
- Output format.
- Error-handling rules.

Never let implementations compute different things. If the parallel version skips validation or the streaming version uses smaller payloads, the benchmark no longer compares the same problem.

### 2.1. Inputs and Outputs

Use records:

~~~java
record Reading(long id, int deviceId, long rawValue) {}

record Aggregate(long count, long sum, long checksum) {
    Aggregate plus(Aggregate other) {
        return new Aggregate(
            count + other.count,
            sum + other.sum,
            checksum + other.checksum
        );
    }
}
~~~

Each event produces a partial aggregate:
- count = 1.
- sum = normalized value.
- checksum = normalized value XOR event ID.

The final result is a Map from deviceId to Aggregate. Immutable result records and maps upon completion allow direct comparison via equals.

Code snippets use records, Flow, and SubmissionPublisher; use JDK 17 or higher to run the project consistently.

### 2.2. Determinism Conditions

The normalize function depends only on rawValue and returns the same result for the same input. Aggregation uses no current time, unseeded randomness, or global variables.

plus adds three fields. In this workload, values are bounded so sums never overflow long. Integer addition is associative and commutative within non-overflow bounds, so partial aggregate merge order does not affect the result.

## 3. Preparing a Reproducible Workload

Use a fixed dataset, for example:
- 100,000 events.
- 32 device IDs.
- Sequentially increasing IDs.
- rawValue generated deterministically.
- Identical input distribution for every implementation.

~~~java
static List<Reading> generateInput(int size, int deviceCount) {
    List<Reading> input = new ArrayList<>(size);

    for (int i = 0; i < size; i++) {
        int deviceId = i % deviceCount;
        long rawValue = (i * 17L) % 1_000_003L;
        input.add(new Reading(i, deviceId, rawValue));
    }

    return List.copyOf(input);
}
~~~

Generate input before timing. Never include dataset generation inside one implementation's timed region while excluding it from another.

### 3.1. Datasets Should Reflect Real Workloads

After the uniform-key baseline, additional profiles can be added:
- Uniform: devices receive roughly equal numbers of events.
- Skewed: a few devices receive most events.
- Small payloads vs. large payloads.
- Datasets fitting in cache vs. exceeding heap/cache budgets.
- Inputs with invalid or duplicate events under a defined policy.

Start with one fixed workload to verify correctness. Change only one characteristic at a time when investigating bottlenecks.

## 4. Shared Processing Function

Use a CPU-bound computation substantial enough to show transform cost. The function below iterates a deterministic integer bit-mixing step:

~~~java
static long normalize(long input) {
    long value = input + 0x9E3779B97F4A7C15L;

    for (int i = 0; i < 80; i++) {
        value ^= value >>> 30;
        value *= 0xBF58476D1CE4E5B9L;
        value ^= value >>> 27;
        value *= 0x94D049BB133111EBL;
        value ^= value >>> 31;
    }

    return value & 0xFFFFFL;
}
~~~

Long multiplications wrap per Java integer arithmetic; this is intentional for bit mixing. The final result is masked to a small range so aggregate totals across the dataset do not overflow.

Shared accumulate function:

~~~java
static void accumulate(
        Map<Integer, Aggregate> state,
        Reading reading) {

    long normalized = normalize(reading.rawValue());

    Aggregate one = new Aggregate(
        1L,
        normalized,
        normalized ^ reading.id()
    );

    state.merge(reading.deviceId(), one, Aggregate::plus);
}
~~~

Do not add I/O, payload logging, or clock calls inside this function. Those costs would skew the execution-model comparison.

## 5. Implementation 1: Sequential Processing

Sequential is the simplest baseline. One thread iterates through the input in order and updates a local map:

~~~java
static Map<Integer, Aggregate> sequential(List<Reading> input) {
    Map<Integer, Aggregate> result = new HashMap<>();

    for (Reading reading : input) {
        accumulate(result, reading);
    }

    return Map.copyOf(result);
}
~~~

Strengths:
- No scheduling or coordination overhead across workers.
- Easy to debug and deterministic processing order.
- No merging of partial state required.
- Uses fewer threads and usually has a predictable memory footprint.

Limitations:
- Only one core runs transforms.
- Does not exploit parallelism for CPU-bound workloads.
- If blocking I/O exists, the single thread sits idle while waiting.

Sequential is not always slower. For small datasets or light transforms, task creation and merge overhead can make the parallel version slower.

## 6. Implementation 2: Parallel with CompletableFuture

Split the input into chunks. Each task processes an independent slice and returns a partial map. The coordinator thread merges results after futures complete.

~~~java
static Map<Integer, Aggregate> processRange(
        List<Reading> input,
        int from,
        int to) {

    Map<Integer, Aggregate> partial = new HashMap<>();

    for (int i = from; i < to; i++) {
        accumulate(partial, input.get(i));
    }

    return partial;
}

static Map<Integer, Aggregate> parallel(
        List<Reading> input,
        Executor executor,
        int parallelism) {

    if (input.isEmpty()) {
        return Map.of();
    }

    int chunkCount = Math.min(input.size(), parallelism * 4);
    int chunkSize = (input.size() + chunkCount - 1) / chunkCount;

    List<CompletableFuture<Map<Integer, Aggregate>>> futures =
        new ArrayList<>();

    for (int start = 0; start < input.size(); start += chunkSize) {
        int from = start;
        int to = Math.min(input.size(), from + chunkSize);

        futures.add(CompletableFuture.supplyAsync(
            () -> processRange(input, from, to),
            executor
        ));
    }

    Map<Integer, Aggregate> result = new HashMap<>();

    for (CompletableFuture<Map<Integer, Aggregate>> future : futures) {
        future.join().forEach(
            (deviceId, aggregate) ->
                result.merge(deviceId, aggregate, Aggregate::plus)
        );
    }

    return Map.copyOf(result);
}
~~~

### 6.1. Why Not Update One Shared Mutable Map?

Each chunk owns its own map. Once futures finish, the coordinator thread merges the maps. This approach:
- Avoids contention on a shared map.
- Reduces synchronization operations.
- Establishes a clear boundary between partial and final results.
- Lets tasks execute independently.

The merge operation must have valid semantics. With the current Aggregate.plus, fields are summed so outcomes are independent of merge order within the chosen range.

### 6.2. Choosing Parallelism

Create the fixed thread pool outside the benchmarked region:

~~~java
int parallelism = Math.max(
    1,
    Math.min(8, Runtime.getRuntime().availableProcessors())
);

ExecutorService parallelExecutor =
    Executors.newFixedThreadPool(parallelism);
~~~

Parallelism should not arbitrarily exceed CPU capacity for CPU-bound workloads. For I/O-bound workloads, concurrency can be higher, yet must be bounded by connection pools, remote quotas, memory, and in-flight budgets.

Chunks that are too small increase scheduling/merge overhead. Chunks that are too large reduce load balancing if per-element processing time varies. Benchmark multiple chunk counts instead of assuming one number is optimal.

### 6.3. Errors and Cancellation

If a future fails, join may throw CompletionException. Real applications must:
- Decide whether to cancel remaining tasks.
- Specify retries per chunk or per event.
- Never commit partial aggregates if the overall job fails its contract.
- Make side effects idempotent if tasks write externally.

The current project computes purely in memory, so it can fail the whole run when any future fails.

## 7. Implementation 3: Streaming with Flow and SubmissionPublisher

Streaming processes items as the publisher emits them. The subscriber declares demand via request(n). SubmissionPublisher has a bounded buffer; when the subscriber slows down, the producer may block when buffer space runs out.

In this project, a single subscriber receives in batches of 64 elements and updates a local aggregate. The subscriber processes callbacks of one subscription sequentially; streaming here demonstrates asynchronous handoff and backpressure rather than automatically adding computational parallelism.

~~~java
static final class AggregatingSubscriber
        implements Flow.Subscriber<Reading> {

    private static final int BATCH_SIZE = 64;

    private final Map<Integer, Aggregate> state = new HashMap<>();
    private final CompletableFuture<Map<Integer, Aggregate>> completed =
        new CompletableFuture<>();

    private Flow.Subscription subscription;
    private int remaining;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        this.remaining = BATCH_SIZE;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(Reading reading) {
        try {
            accumulate(state, reading);

            remaining--;
            if (remaining == 0) {
                remaining = BATCH_SIZE;
                subscription.request(BATCH_SIZE);
            }
        } catch (RuntimeException error) {
            subscription.cancel();
            completed.completeExceptionally(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        completed.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        completed.complete(Map.copyOf(state));
    }

    CompletableFuture<Map<Integer, Aggregate>> result() {
        return completed;
    }
}
~~~

Streaming runner method:

~~~java
static Map<Integer, Aggregate> streaming(
        List<Reading> input,
        Executor executor) {

    AggregatingSubscriber subscriber = new AggregatingSubscriber();

    try (SubmissionPublisher<Reading> publisher =
            new SubmissionPublisher<>(executor, 256)) {

        publisher.subscribe(subscriber);

        for (Reading reading : input) {
            publisher.submit(reading);
        }

        publisher.close();
        return subscriber.result().join();
    }
}
~~~

### 7.1. Reading the Streaming Implementation Semantics

- Publisher emits Reading items.
- Subscriber receives Subscription and requests the first 64 elements.
- Subscriber processes each element.
- After handling 64 elements, subscriber requests 64 more.
- Publisher uses a buffer of up to 256 elements as configured.
- When subscriber falls behind, submit may block waiting for capacity.
- close signals end of source; the future completes when subscriber receives onComplete.

Buffer capacity and demand batch size are distinct parameters. Demand is the quantity requested by the subscriber; buffer is the capacity holding pending items. Do not raise both unboundedly to mask a slow downstream.

### 7.2. Streaming Is Not Automatically Faster

In this example, there is only one subscriber and one aggregation thread. It demonstrates:
- Incremental processing.
- No intermediate output list needed.
- Demand/backpressure.
- Dispatch and queueing costs.
- Starting processing before the producer finishes emitting all inputs.

It does not demonstrate parallel computation. For parallel streaming, design multiple partitions/subscribers or bounded operator concurrency, then merge state with deterministic semantics.

## 8. Managing Executors and Lifecycles

Create executors outside the timed region so thread-pool startup cost is not charged to one implementation while skipped in another.

~~~java
int parallelism = Math.max(
    1,
    Math.min(8, Runtime.getRuntime().availableProcessors())
);

ExecutorService parallelExecutor =
    Executors.newFixedThreadPool(parallelism);

ExecutorService streamExecutor =
    Executors.newSingleThreadExecutor();

try {
    // Run correctness checks and benchmarks here.
} finally {
    parallelExecutor.shutdown();
    streamExecutor.shutdown();
}
~~~

In real applications, call awaitTermination with a timeout and handle lingering tasks on shutdown. Never call shutdown before futures or subscribers complete.

Do not share a single-thread executor across parallel tasks and subscribers if code can wait on itself; doing so can cause starvation or deadlock.

### 8.1. Assembling the Implementations into a Runnable Program

The snippets above are methods and nested types inside one Java class, e.g., DataflowBenchmark. The main method below wires input, executors, correctness checks, and benchmarks:

~~~java
public static void main(String[] args) {
    int size = 100_000;
    int deviceCount = 32;
    int parallelism = Math.max(
        1,
        Math.min(8, Runtime.getRuntime().availableProcessors())
    );

    List<Reading> input = generateInput(size, deviceCount);

    ExecutorService parallelExecutor =
        Executors.newFixedThreadPool(parallelism);
    ExecutorService streamExecutor =
        Executors.newSingleThreadExecutor();

    try {
        Map<Integer, Aggregate> expected = sequential(input);

        java.util.function.Supplier<Map<Integer, Aggregate>> parallelRun =
            () -> parallel(input, parallelExecutor, parallelism);
        java.util.function.Supplier<Map<Integer, Aggregate>> streamingRun =
            () -> streaming(input, streamExecutor);

        if (!expected.equals(parallelRun.get())) {
            throw new AssertionError("Parallel result mismatch");
        }
        if (!expected.equals(streamingRun.get())) {
            throw new AssertionError("Streaming result mismatch");
        }

        long sequentialNanos =
            measureNanos(() -> sequential(input), expected, 5);
        long parallelNanos =
            measureNanos(parallelRun, expected, 5);
        long streamingNanos =
            measureNanos(streamingRun, expected, 5);

        printResult("Sequential", sequentialNanos, size);
        printResult("Parallel", parallelNanos, size);
        printResult("Streaming", streamingNanos, size);
    } finally {
        parallelExecutor.shutdown();
        streamExecutor.shutdown();
    }
}

static void printResult(String name, long elapsedNanos, int eventCount) {
    double elapsedMs = elapsedNanos / 1_000_000.0;
    double throughput = eventCount / (elapsedNanos / 1_000_000_000.0);

    System.out.printf(
        Locale.ROOT,
        "%s median=%.3f ms throughput=%.0f events/s%n",
        name,
        elapsedMs,
        throughput
    );
}
~~~

Add the required imports at the top of the file:

~~~java
import java.util.*;
import java.util.concurrent.*;
~~~

When running on a real machine, record the JDK, available CPU count, and memory limits alongside results. This main method checks outputs first, warms up, and takes the median of five iterations; it is an educational harness, not a replacement for JMH or production load testing.

## 9. Verifying Correctness Before Timing

Run sequential first to establish the expected result. Then run parallel and streaming and compare the result maps:

~~~java
Map<Integer, Aggregate> expected = sequential(input);

Map<Integer, Aggregate> parallelResult =
    parallel(input, parallelExecutor, parallelism);

Map<Integer, Aggregate> streamingResult =
    streaming(input, streamExecutor);

if (!expected.equals(parallelResult)) {
    throw new AssertionError("Parallel output differs from sequential baseline");
}

if (!expected.equals(streamingResult)) {
    throw new AssertionError("Streaming output differs from sequential baseline");
}
~~~

Verify:
- Number of devices in output.
- Count per device.
- Sum per device.
- Checksum per device.
- Total count across all devices equals input size.

### 9.1. Why Is Comparing Only Total Count Insufficient?

One dropped event and another event processed twice can still leave total count equal to input size. Comparing maps per key and checksums catches many more bugs. In production systems, reconcile by event ID or sequence and explicitly check for duplicates/missing items.

### 9.2. Reproducibility

Run the same input multiple times:
- Sequential must produce the same expected result.
- Parallel must produce the same result even when tasks complete in different orders.
- Streaming must produce the same result even when producer/consumer scheduling varies.

If results vary with parallelism, look for shared mutable state, non-associative merges, uncontrolled timestamps/randomness, or repeated side effects.

## 10. Measuring Elapsed Time and Throughput

Measure duration with System.nanoTime(). Input generation and executor creation stay outside the timed region.

~~~java
static long measureNanos(
        java.util.function.Supplier<Map<Integer, Aggregate>> operation,
        Map<Integer, Aggregate> expected,
        int iterations) {

    operation.get(); // warm-up

    List<Long> samples = new ArrayList<>();

    for (int i = 0; i < iterations; i++) {
        long started = System.nanoTime();
        Map<Integer, Aggregate> actual = operation.get();
        long elapsed = System.nanoTime() - started;

        if (!expected.equals(actual)) {
            throw new AssertionError("Output mismatch during measurement");
        }

        samples.add(elapsed);
    }

    Collections.sort(samples);
    return samples.get(samples.size() / 2);
}
~~~

Approximate throughput:

\[
Throughput = \frac{NumberOfEvents}{ElapsedSeconds}
\]

If the input has 100,000 events and one run takes 0.5 seconds, throughput is roughly 200,000 events/s.

Latency here is the elapsed time for processing the entire dataset. It is not per-event p99 latency. To measure per-event p95/p99, instrument timestamps at stage boundaries or use an appropriate benchmarking framework.

### 10.1. Median and Multiple Runs

Using the median across multiple iterations reduces the impact of an anomalous run. Even so, this simple timing loop remains subject to JIT, GC, CPU frequency scaling, OS scheduling, and benchmark execution order.

Do not treat a single run's result as conclusive. Alternate mode order, run across multiple forked processes, and use JMH for rigorous microbenchmarks.

## 11. Recording Resource Metrics

For each mode, record the same metric groups:

| Group | Metric | Meaning |
| --- | --- | --- |
| CPU | Process CPU time/utilization | CPU consumption |
| CPU | CPU time per event | Average compute cost |
| Memory | Heap used and peak | JVM memory footprint |
| Memory | Allocation rate and GC pause | Object allocation/GC overhead |
| Queue | Queue depth and oldest item age | Waiting level in pipeline |
| Streaming | Publisher lag, submit wait, and subscriber demand | Whether subscriber keeps up |
| Parallel | Active workers, task queue, and completions | Whether executor is saturated |
| Output | Count, sum, checksum | Correctness |

Not every metric shares a common portable API. Use JMX/JFR or runtime metrics for the JVM; executor instrumentation for task queues; and framework metrics for runners when deployed on real engines.

With SubmissionPublisher, you can read estimated lag via estimateMaximumLag(). Time around submit calls to estimate producer wait; track requested vs. processed items to understand demand. These are observational measurements, not per-event sink latency measurements.

### 11.1. Interpreting Results

- Parallel faster with near-saturated CPU: workload is likely CPU-bound and scaling across cores.
- Parallel slower: chunks too small, merge overhead, contention, or parallelism exceeding capacity.
- Streaming slower yet lower memory and better freshness: dispatch cost traded for incremental processing and backpressure.
- Streaming buffer growing continuously: consumer cannot keep up with producer or demand is mismanaged.
- All three slow: transform, dataset, CPU quota, or environment may be the bottleneck.
- Outputs differ: correctness has not passed; never use timings to draw conclusions.

## 12. Designing Fair Experiments

Hold constant:
- Dataset and input order.
- Normalize and aggregate algorithms.
- JVM/JDK version.
- CPU/memory quotas.
- Warm-up policy.
- Iteration count.
- Machine conditions.
- Output verification.

Vary only the execution model or the single parameter under study. Record:
- Dataset size.
- Device count and key distribution.
- Parallelism and chunk count.
- Streaming buffer capacity and demand batch size.
- Median elapsed time.
- Throughput.
- CPU/memory/GC.
- Queue depth and backpressure events.
- Correctness outcome.

### 12.1. Avoiding Flawed Benchmarks

Do not:
- Generate inputs inside the timed region for one mode while excluding it for another.
- Measure only once.
- Skip JIT warm-up.
- Leave results unread so JIT optimizes away computation.
- Compare CPU-bound sequential with I/O-bound parallel.
- Use different datasets.
- Look solely at throughput while ignoring latency and memory.
- Run benchmarks concurrently on the same machine and compare results.
- Rely on a simple nanoTime loop instead of JMH when high precision is required.

## 13. Extension Experiments

### 13.1. Varying Dataset Size

Run with 1,000, 10,000, 100,000, and 1,000,000 events. Observe the crossover point where task/stream setup costs begin to pay off via processing gains.

### 13.2. Varying Parallelism

Test 1, 2, 4, and 8 workers. Plot throughput against worker count. If throughput plateaus or drops, inspect CPU saturation, memory bandwidth, merge cost, and scheduling overhead.

### 13.3. Varying Chunk Size

Test chunk counts equal to parallelism, 2x, 4x, and 8x parallelism. Smaller chunks improve load balancing at the expense of more futures and merge overhead.

### 13.4. Varying Streaming Demand and Buffer

Test demand batches 1, 16, 64, 256; buffer capacities 32, 128, 256, 1024. Observe:
- Producer wait time.
- Subscriber lag.
- Memory.
- Throughput.
- Latency.
- Burst absorption ability.

Larger buffers can boost throughput during short bursts, yet hold more objects and delay overload detection.

### 13.5. Adding a Slow Downstream

Inject a controlled delay into streaming processing. Observe how the producer is throttled when the subscriber requests slowly. For the parallel version, bound the executor queue/in-flight tasks to compare backpressure/admission control.

## 14. Negative Tests and Failure Scenarios

Add scenarios:
1. Empty input: all three modes return an empty map.
2. Single device: count/sum/checksum must match.
3. Multiple devices: key grouping is accurate.
4. Duplicate event ID: define policy as reject, dedup, or count both; apply identically across all modes.
5. Transform throws exception: run must not return partial success.
6. Executor rejects task: parallel mode must report failure clearly.
7. Subscriber onError: streaming future must complete exceptionally.
8. Slow subscriber: publisher buffer does not grow unboundedly.
9. Cancellation: stops receiving further data per contract.
10. Large dataset: memory stays within budget.
11. Reversed input order: aggregates remain identical because merge is order-independent.
12. Changing parallelism: output remains unchanged.

The goal is verifying correctness, error propagation, resource bounds, and recovery behavior together.

## 15. Reporting Results

Use this table to record actual measured numbers:

| Metric | Sequential | Parallel | Streaming |
| --- | ---: | ---: | ---: |
| Median elapsed time | Measure | Measure | Measure |
| Throughput | Measure | Measure | Measure |
| CPU utilization | Measure | Measure | Measure |
| Peak heap | Measure | Measure | Measure |
| Allocation/GC | Measure | Measure | Measure |
| Queue/buffer peak | N/A or input iterator | Task queue | Publisher buffer |
| Backpressure wait | N/A | Rejection/admission | Submit/demand |
| Output equality | PASS/FAIL | PASS/FAIL | PASS/FAIL |

Never fill in hypothetical numbers as though measured on a machine. Record environment, configuration, and empirical results after running.

### 15.1. Conclusion Template

A strong conclusion answers:
- Which mode was fastest for this dataset?
- Was the difference larger than run-to-run variance?
- Did parallelism scale nearly linearly?
- How did streaming trade throughput for memory/freshness/backpressure?
- Was the bottleneck CPU, scheduling, queues, or merging?
- Did results remain identical across input orders and parallelism settings?
- Which mode best matches the workload's latency, memory, and operational needs?

Never conclude one model is universally faster than another from a single dataset and machine.

## 16. Acceptance Criteria

- [ ] All three modes use the same immutable input dataset.
- [ ] All three modes use the same normalize and accumulate functions.
- [ ] Sequential produces the expected reference result.
- [ ] Parallel splits chunks and runs via CompletableFuture.
- [ ] Parallel merges partial aggregates without a shared mutable map.
- [ ] Streaming uses Publisher/Subscriber and demand.
- [ ] Streaming buffer has finite capacity.
- [ ] All three output maps are equal.
- [ ] Total count equals input event count.
- [ ] Benchmarks include warm-up and multiple iterations.
- [ ] Elapsed time and throughput are recorded for each mode.
- [ ] Observable resource/queue metrics are recorded.
- [ ] Negative tests cover errors and cancellation.
- [ ] Report distinguishes streaming from parallelism.
- [ ] Does not claim a simple benchmark replaces JMH/production load tests.

## 17. Extension Exercises

1. Replace the CPU-bound transform with simulated I/O having timeouts; compare a dedicated I/O executor.
2. Run a skewed-key dataset and measure chunk durations if partitioned by key.
3. Add device-based partitioning and merge results per partition.
4. Create multiple subscribers and route events by key; preserve required per-key ordering.
5. Add a bounded queue in front of the CompletableFuture executor and define a rejection policy.
6. Use JMH to microbenchmark normalize and Aggregate.plus separately.
7. Use JFR to compare allocations, CPU samples, and thread parking.
8. Measure producer wait when SubmissionPublisher's buffer fills up.
9. Inject subscriber failures and check publisher/producer shutdown.
10. Run a soak test and observe heap, GC, and queues over many iterations.
11. Compare map aggregation against columnar arrays for fixed-key workloads.
12. Write a trade-off report covering throughput, latency, memory, and complexity.

## 18. Self-Check Questions

1. **Why is sequential the baseline?** Easy to verify, zero scheduling/merge overhead, and establishes the expected result.
2. **How does the parallel version split data?** Splits into independent chunks, with each future returning a partial aggregate.
3. **Why avoid a shared mutable map?** Avoids contention and races; merging partial results is cleaner.
4. **What properties must the merge operation have?** Associativity; commutativity if merge order varies.
5. **Does CompletableFuture bound task submission automatically?** No; it requires an executor/queue/in-flight policy.
6. **What does SubmissionPublisher do?** Emits items asynchronously to subscribers and manages a buffer.
7. **What does request(n) mean?** Subscriber signals how many items it has demand for.
8. **Does streaming mean parallel?** No; this example processes a single subscriber's callbacks sequentially.
9. **Why must buffers be bounded?** To cap memory and expose overload rather than accumulating unboundedly.
10. **Why compare outputs before timings?** Fast yet wrong is not a valid optimization.
11. **Is elapsed time the same as per-event p99 latency?** No; it covers the entire dataset, requiring per-event instrumentation for individual event latency.
12. **When is JMH needed?** When rigorous JVM/microbenchmarking with controlled warm-up, forks, and measurements is required.

## 19. Terms to Remember

| Term | Meaning |
| --- | --- |
| **Sequential execution** | Execution in order on a single control flow |
| **Parallel execution** | Multiple work units running concurrently across multiple resources |
| **Streaming execution** | Processing items as data arrives rather than waiting for an entire batch |
| **CompletableFuture** | Abstraction representing a result completing in the future |
| **Publisher** | Component emitting elements in Reactive Streams |
| **Subscriber** | Component receiving elements |
| **Subscription** | Request/cancel contract between publisher and subscriber |
| **Demand** | Number of elements requested by the subscriber |
| **Backpressure** | Throttling upstream according to downstream capacity |
| **Bounded buffer** | Buffer with finite capacity |
| **Chunk** | Subset of inputs processed independently |
| **Partial aggregate** | Local aggregation result for one chunk |
| **Merge** | Combining partial results into a final result |
| **Throughput** | Completed events per unit of time |
| **Elapsed time** | Duration from start to finish of a run |
| **Warm-up** | Phase stabilizing JIT, caches, and runtime |
| **JMH** | JVM benchmarking framework |
| **Coordinated omission** | Latency measurement bias when a load generator slows requests while the system is slow |

## 20. Conclusion

This project processed the same workload under three execution models. Sequential provides a simple baseline; CompletableFuture splits work into chunks and merges partial aggregates; Flow/SubmissionPublisher processes data incrementally with demand and a bounded buffer. Correctness was verified by comparing complete per-device aggregates before evaluating timings.

No single mode is always fastest. Parallel can raise throughput for sufficiently large CPU-bound workloads at the cost of scheduling and merge overhead. Streaming supports incremental processing and backpressure without inherently creating parallelism. Sequential can excel on small workloads. Measure with identical inputs, identical computations, explicit warm-up, multiple iterations, and resource metrics; then choose an execution model matching throughput, latency, memory, correctness, and operational needs.
