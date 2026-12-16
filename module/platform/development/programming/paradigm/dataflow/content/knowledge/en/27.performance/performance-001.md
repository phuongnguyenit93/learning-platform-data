# Throughput, Latency, and Processing-Time Variance

## 1. Measuring Dataflow Performance with the Right Questions

A pipeline can process tens of thousands of records per second and still fail requirements if most records wait too long in a queue. Conversely, a pipeline with low latency under light load can quickly become unstable when the source emits faster than a downstream stage can handle. Therefore, dataflow performance must be viewed through processing speed, per-record completion time, and how much that time fluctuates.

The three central metrics are:

- **Throughput:** the number of records or bytes processed per unit of time.
- **Latency:** the time from a defined start point until the record completes at an end point.
- **Processing-time variance:** the degree to which processing time varies across records or across runs.

These three metrics are closely related but not interchangeable. High throughput does not guarantee low latency. Low average latency does not guarantee a good p99. A stage with a stable average service time that occasionally experiences GC pauses or slow I/O can produce very high tail latency.

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. We will analyze per-stage timing, queueing delay, Little’s Law, latency distributions, bottlenecks, and how to design repeatable benchmarks. Examples focus on Java pipelines, CompletableFuture, and Reactive Streams.

After this lesson, you will be able to:

1. Define throughput, latency, service time, queueing delay, and variance.
2. Calculate actual throughput and estimate queue fill time.
3. Apply Little’s Law in a stable system.
4. Read p50, p95, and p99 and identify tail latency.
5. Identify bottlenecks in a multi-stage, multi-branch graph.
6. Design micro, component, and end-to-end benchmarks.
7. Avoid biases from warm-up, coordinated omission, and unrepresentative test data.
8. Measure performance using JMH, metrics, and histograms.
9. Tune batch size, concurrency, queues, and executors based on measurements.
10. Establish pipeline capacity and SLOs.

## 2. Distinguishing Performance Metrics

| Metric | Definition | Common Units |
|---|---|---|
| Throughput | Number of records completed per unit of time | record/s, events/s |
| Data throughput | Amount of data completed per unit of time | MB/s, GB/s |
| Latency | Time from start point to end point | ms, µs, s |
| Service time | Time a stage actually spends processing a record | ms, µs |
| Queueing delay | Time a record waits before being processed | ms, s |
| In-flight | Number of records received but not yet completed | record |
| Utilization | Proportion of time a resource is busy | % |
| Variance | Mean squared deviation around the average | ms², s² |
| Standard deviation | Square root of variance | ms, s |
| Tail latency | Latency at the tail of the distribution | p95, p99, p99.9 |

The measurement scope must be stated explicitly. Throughput can mean the source emission rate, the rate a Processor receives input, the sink commit rate, or the end-to-end rate. These numbers are not necessarily equal.

Similarly, latency can be measured from when the source reads data, when a record enters a queue, when a Processor begins running, or when the sink confirms commit. When comparing two systems, you must use the same start point, end point, and data unit.

## 3. What Makes Up a Record's Latency?

In a multi-stage pipeline, end-to-end latency typically consists of several components:

\[
L_{e2e} =
T_{source} +
T_{queue} +
T_{service} +
T_{transfer} +
T_{sink}
\]

Where:
- \(T_{source}\): time waiting for or reading data from the source.
- \(T_{queue}\): total wait time across queues.
- \(T_{service}\): logic execution time across stages.
- \(T_{transfer}\): serialization, network, copying, or handoff between stages.
- \(T_{sink}\): time to write and confirm at the destination.

This is a breakdown for investigation; exact boundaries depend on how instrumentation is placed. Some durations may overlap when the pipeline runs in parallel. Do not add overlapping durations as if they always execute sequentially.

Example of a record passing through three stages:

```text
Source read             3 ms
Queue before validate   2 ms
Validate service        1 ms
Queue before enrich    18 ms
Enrich service          4 ms
Queue before sink      35 ms
Sink commit             7 ms
--------------------------------
End-to-end              70 ms
```

In this example, total service time is only 12 ms, yet the record takes 70 ms end-to-end. Optimizing only the validate or enrich code yields very little maximum improvement because most of the time is spent in queues.

### 3.1. Service Time Is Not Latency

Service time measures how long a stage actually works on a record. Latency also includes time the record spends waiting to be assigned a worker, waiting in a queue, waiting for a connection, or waiting on external resources.

A Processor with a 2 ms service time but 500 ms queueing delay still yields roughly half a second of latency. Speeding up the Processor's code may not address the root cause if the worker pool or downstream is saturated.

### 3.2. Measuring at the Right Boundaries

Attach timestamps or spans at meaningful boundaries:
- Source accepted.
- Record enqueued.
- Consumer starts processing.
- Stage completed.
- Sink commit.

Within the same JVM, use a monotonic clock such as System.nanoTime to measure duration. Do not use System.currentTimeMillis to compute short intervals because the wall-clock time can be adjusted.

Wall-clock timestamps are useful for logs and event correlation. When measuring duration across multiple hosts, trace/span instrumentation and clock synchronization are required; subtracting two wall-clock timestamps from unsynchronized machines can produce invalid results.

## 4. Throughput: Actual Completion Rate

End-to-end throughput is calculated as:

\[
Throughput = \frac{N_{completed}}{\Delta t}
\]

If 120,000 records complete in 60 seconds, the average throughput is 2,000 records/s.

Distinguish three rates:

- **Offered rate:** the rate at which the producer attempts to send.
- **Accepted rate:** the rate at which the pipeline accepts data.
- **Completion rate:** the rate at which data completes at the sink or final boundary.

When a pipeline is healthy and has no drops or rejections, the three rates can be close during steady state. Under overload, the offered rate can exceed the accepted rate; queues grow or backpressure slows down the producer. If drops occur, accepted and completion rates must be defined per contract so data loss is not hidden.

### 4.1. Record Throughput vs. Byte Throughput

Records/s is suitable when records are relatively uniform in size. If payload sizes vary widely, also measure bytes/s. A pipeline may process many small records quickly yet slow down on large payloads due to network, disk, or serialization.

### 4.2. Average Throughput Can Hide Pauses

A 1-minute measurement can show an average of 10,000 records/s even if the pipeline stalled for 10 seconds and then sped up to catch up. Observe throughput over short time windows, such as 1 second or 10 seconds, alongside latency and queue age.

Do not choose a window so short that metrics become noisy due to batching or scheduling.

## 5. Queueing Delay and the Relationship Between Arrival Rate and Service Rate

Let:
- λ (lambda): arrival rate, number of records arriving per second.
- μ (mu): service capacity, number of records a worker or stage processes per second.
- c: number of parallel workers.
- Q: number of records waiting in the queue.

With a single simple worker, when λ is less than μ, the stage can process stably if the workload has no sustained bursts. As λ approaches μ, spare capacity shrinks and wait times can rise sharply. When λ exceeds total capacity over a sustained period, the backlog grows.

With c workers of equivalent capability, theoretical total service capacity is approximately c × μ. This is only an approximation: contention, locks, connection pools, CPU, I/O, and scheduling overhead can reduce actual throughput.

Approximate utilization of the stage is:

ρ = λ / (c × μ)

When ρ is close to 1, the stage has little headroom to absorb bursts or abnormal processing times. Consequently, a system that reaches maximum throughput in a short benchmark may lack sufficient headroom for production.

## 6. Little’s Law: Relating Count, Throughput, and Time

Little’s Law states:

L = λ × W

Where:
- L: average number of items inside the system or a chosen boundary, including items waiting and being processed if the boundary covers both.
- λ: average throughput passing through the boundary in steady state.
- W: average time an item spends within that boundary.

For example, a pipeline completes an average of 500 records/s and holds an average of 2,000 in-flight records. The average time a record stays within the boundary is:

W = L / λ = 2,000 / 500 = 4 seconds

If the target average latency is 2 seconds at a throughput of 500 records/s, the corresponding average in-flight record count under Little’s Law is about 1,000.

### 6.1. Applicability Conditions

Little’s Law applies to a long-term stable system with consistent measurement boundaries. Do not take the queue depth of one stage and divide it by the throughput of the whole system if the two numbers belong to different boundaries.

During a period when the backlog is continuously growing, the system is not in steady state; do not use the formula to claim long-term latency will remain unchanged.

### 6.2. Using Little’s Law to Detect Problems

If throughput stays nearly constant while the in-flight count increases continuously, the average residence time tends to increase. If queue depth grows without an increase in completion rate, a downstream stage may have reached capacity or be bottlenecked by a dependency.

Little’s Law helps cross-check consistency between count, rate, and latency metrics. It does not by itself identify which Processor is the bottleneck; each queue and stage must be measured.

## 7. Variance: Why Processing Time Is Not Constant

Two records passing through the same Processor can take different amounts of time because of:
- Different payload sizes.
- Different cache hits/misses.
- Some records requiring an external API call or database query.
- GC, JIT compilation, and CPU scheduling.
- Lock contention or connection pool contention.
- Network jitter and storage latency.
- Key skew sending more data to one partition.
- Retries, timeouts, or batch flushes.

If only mean service time is stored, very slow executions can be masked by a large number of fast records.

### 7.1. Variance and Standard Deviation

For observations x1, x2, ..., xn, the mean is the sum of observations divided by n.

Sample variance is typically estimated by the sum of squared deviations of each observation from the mean, divided by n − 1:

s² = Σ(xi − mean)² / (n − 1)

Standard deviation is the square root of variance. Its unit matches the original time unit, making it easier to interpret than variance.

### 7.2. Coefficient of Variation

When comparing stages with different means, you can use:

CV = standard deviation / mean

A high CV indicates relatively high dispersion. CV does not replace histograms or percentiles; it is a summary statistic and can be unstable when the mean is near 0 or the distribution has a very long tail.

## 8. Percentiles and Tail Latency

A percentile indicates the threshold below which a given percentage of observations fall.

- p50: median; half of observations are faster than or equal to this value.
- p90: 90% of observations are faster than or equal to this value.
- p95: 95% of observations are faster than or equal to this value.
- p99: 99% of observations are faster than or equal to this value.
- p99.9: 99.9% of observations are faster than or equal to this value.

Example:

| Metric | Latency |
|---|---:|
| p50 | 12 ms |
| p90 | 24 ms |
| p95 | 40 ms |
| p99 | 280 ms |
| p99.9 | 1.2 s |

A 12 ms median looks very good, but 1% of records are slower than around 280 ms. If the pipeline processes millions of events, this small percentage still represents a large number of high-latency requests.

### 8.1. Why p95/p99 Matter

Users or downstream systems often experience the slowest requests, especially in synchronous workflows or fan-outs that must wait for all branches. In a fan-out, the completion time of a request is typically dominated by the slowest branch, so the tail latency of individual branches can amplify the tail latency of the entire workflow.

### 8.2. Do Not Derive the Percentile of a Sum from Stage Percentiles

If stage A has p99 of 20 ms and stage B has p99 of 30 ms, you cannot conclude that end-to-end p99 equals 50 ms. Distributions, correlations, and execution order affect the result. Measure end-to-end and per-stage latency directly.

### 8.3. Histograms Are Better Than Storing Only the Mean

Histograms preserve timing distributions in buckets, enabling backend percentile calculations and before/after optimization comparisons. If only the mean is stored, p95 or p99 cannot be reconstructed from the mean alone.
## 9. How Variance Increases Queueing and Tail Latency

When a consumer has a stable service time, queues are usually easier to predict. When service time fluctuates widely, some slow records occupy workers longer, forcing subsequent records to wait. Those slow records can create backlog clusters, increasing queueing delay even for records that are normally very fast to process.

An example:
- Most records are processed in 2 ms.
- Some records require a database query and take 200 ms.
- The worker pool has only a few workers.
- Slow records hold workers longer, making normal records wait in line.

Therefore, a record's latency depends not only on its own service time, but also on the workload sharing the workers and queues.

### 9.1. High Utilization Makes Tails Sensitive to Fluctuations

When utilization approaches 100%, workers are almost always busy. A small burst or a single slow task can force many other records to wait. Increasing concurrency can add capacity, but it can also increase contention and variance.

There is no single utilization target suitable for every system. Measure at target load, burst load, and failure load; keep enough headroom for real-world fluctuations.

### 9.2. The M/M/1 Model Is Only Intuition

In a simple M/M/1 queueing model, arrivals and service times are assumed to follow exponential distributions with one server and a stable system. Average residence time rises rapidly as the arrival rate approaches the service rate. This model is useful for understanding why queueing delay spikes near saturation, but it does not replace benchmarking for pipelines with batching, multiple workers, partitioning, or complex service-time distributions.

## 10. Finding Bottlenecks in a Dataflow Graph

A graph may have multiple sequential stages, fork into multiple branches, and join at an aggregation point. End-to-end throughput is usually limited by the stage with the lowest capacity along a mandatory path.

```mermaid
flowchart LR
    S["Source<br/>5,000 rec/s"] --> V["Validate<br/>6,000 rec/s"]
    V --> F["Fork"]
    F --> A["Enrich A<br/>4,000 rec/s"]
    F --> B["Enrich B<br/>900 rec/s"]
    A --> J["Join"]
    B --> J
    J --> W["Sink<br/>2,000 rec/s"]
```

In this illustrative example, branch B handles only about 900 records/s. If every record must pass through both branches and the join waits for all results, branch B can limit the workflow's throughput. A sink at 2,000 records/s is not the bottleneck until branch B is improved.

These are illustrative capacities, not benchmark figures. In practice, you need to measure:
- Input/output rate of each Processor.
- Service time and p95/p99 of each stage.
- Queue depth, queue bytes, and oldest item age.
- Active task count and waiting task count.
- Retry, rejection, and error rates.
- Throughput at the sink after commit.

### 10.1. Queue Growth Is a Symptom, Not a Final Diagnosis

A growing queue shows that the arrival rate exceeds the departure rate over the observation interval. It does not yet tell you whether the cause is CPU, database, network, lock, batch flush, or worker pool.

Measure service time and resource utilization of the downstream stage. If service time increases alongside database latency, investigate the dependency. If service time is stable while queue wait grows, there may be too few workers or a scheduling bottleneck.

### 10.2. Fork and Join Change Latency

In parallel branches, latency up to the join point is usually dominated by the last branch to finish. Speeding up an already fast branch may not make the workflow faster if another branch remains slow.

If business requirements allow, you can split mandatory branches from best-effort branches, returning the primary result first and processing analytics afterward. Changing these semantics requires product/business approval; it is not merely a technical optimization.
## 11. Concurrency, Parallelism, and Capacity

Concurrency is the number of tasks that can make progress simultaneously; parallelism is the number of tasks actually running at the same time across multiple cores or workers. Increasing concurrency does not guarantee higher throughput.

For a stage, theoretical capacity can be estimated as:

Capacity ≈ worker_count / mean_service_time

For example, with 8 workers and an average service time of 4 ms per record, theoretical capacity is about 2,000 records/s. Actual numbers are lower if there is overhead, contention, I/O, or idle worker gaps.

### 11.1. When Adding Workers Stops Helping

- CPU is already saturated.
- Connection pool lacks connections.
- Database has reached its limit.
- Lock contention increases.
- Network or disk is the bottleneck.
- Downstream queue is full.
- Scheduler and context switching add overhead.

Measure throughput and latency after each concurrency step. Stop increasing when throughput stops rising appreciably or when tail latency, error rate, and resource usage degrade.

### 11.2. Executors in CompletableFuture

With CompletableFuture, measure both the time a task spends in the executor queue and the time it spends executing. Using the common ForkJoinPool for every kind of task can mix CPU-bound work with blocking I/O, causing one group of tasks to starve or disrupt the other.

Separate executors by workload type when needed:
- CPU-bound: pool sized appropriately for core count and computation cost.
- Blocking I/O: pool with capacity based on connection and downstream limits.
- Scheduled/retry: dedicated executor so timers are not blocked by long-running tasks.

Set queue bounds and rejection policies. Unbounded executor queues can mask overload by turning it into steadily increasing latency and memory usage.

### 11.3. Reactive Streams Do Not Automatically Increase Capacity

Backpressure regulates in-flight data based on demand. It prevents pushing too much data into a consumer, but it does not make a slow Processor run faster. If demand stays low because downstream is slow, optimize the stage, increase capacity in a controlled way, or change the architecture.
## 12. Designing Benchmarks by Tier

No single benchmark answers every question. Separate at least three tiers:

| Benchmark Tier | Scope | Question |
|---|---|---|
| Microbenchmark | A small function or operator | How much CPU/time does this transformation cost? |
| Component benchmark | A Processor, executor, or adapter | How many records/s and what p95 does the stage achieve? |
| End-to-end benchmark | Entire graph from source to sink | What are the pipeline's actual throughput and latency? |

Microbenchmarks help compare implementations but do not represent the whole system. Component benchmarks show which stage is slow. End-to-end benchmarks reveal queues, networks, sinks, and interactions between stages.

### 12.1. Microbenchmarks

Use microbenchmarks to compare two ways to parse, transform, serialize, or compute on the same data. Avoid benchmarking an expression so tiny that harness overhead exceeds the work being measured.

### 12.2. Component Benchmarks

Isolate a stage while keeping important factors such as payload size, executor, connection pool, and concurrency. If you remove all queues and networking, results represent only the isolated logic.

### 12.3. End-to-End Benchmarks

Use a topology close to production, including source, queues, fork/join, retry policy, and sink. Measure accepted rate, completion rate, end-to-end latency, queue age, and resource usage across the entire route.

## 13. Repeatable Benchmarking Process

A trustworthy benchmark must control factors that cause results to fluctuate:

1. **Workload:** use payload sizes, record distributions, key skew, and error rates close to real data.
2. **Warm-up:** let the JVM run long enough for JIT, class loading, and caches to stabilize before collecting data.
3. **Steady state:** compare measurement intervals only after the pipeline has reached steady state.
4. **Repeated runs:** run multiple forks/trials and report the result distribution, not just a single best run.
5. **Environment:** record CPU, RAM, JVM, GC, kernel/container limits, and dependency versions.
6. **Isolation:** minimize background tasks and competing benchmarks.
7. **Measurement overhead:** do not log every record or allocate excessive measurement objects on the hot path.
8. **Correctness:** verify output before trusting throughput numbers.
9. **Baseline:** save measurements before making changes to compare under identical conditions.
10. **Stop condition:** set load, duration, and resource limits for stress tests.

### 13.1. Warm-up and JIT

The JVM can change how code executes once methods become hot. Measuring from the very first invocation can include class loading, JIT compilation, and initialization. Use warm-up iterations and multiple forks so results depend less on initial JVM state.

### 13.2. Caching and Data

A benchmark that repeats a single record may measure cache hits rather than realistic workload behavior. Use a sufficiently diverse dataset and control cache state according to the question being answered.

### 13.3. Do Not Cherry-Pick the Best Result

Choosing the fastest run as the main result often hides noise and tails. Report the mean/median across runs, dispersion, configuration, and relevant percentiles.
## 14. Using JMH for Java Microbenchmarks

JMH is a dedicated harness for benchmarking Java/JVM code. It manages warm-up, measurement iterations, forks, and several JVM optimization pitfalls.

The example below measures a transformation over a list of values. Two benchmark methods use different modes: Throughput to measure invocations per second and SampleTime to observe the time distribution per invocation.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class TransformBenchmark {

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = IntStream.range(0, 1024).boxed().toList();
    }

    @Benchmark
    @BenchmarkMode(Mode.Throughput)
    @OutputTimeUnit(TimeUnit.SECONDS)
    public long transformThroughput() {
        return sumTransformedValues();
    }

    @Benchmark
    @BenchmarkMode(Mode.SampleTime)
    @OutputTimeUnit(TimeUnit.MICROSECONDS)
    public long transformSampleTime() {
        return sumTransformedValues();
    }

    private long sumTransformedValues() {
        long total = 0;
        for (int value : values) {
            total += Integer.rotateLeft(value * 31, 7);
        }
        return total;
    }
}
```

The return value keeps the computation observable, reducing the risk that the compiler eliminates work with no side effects. In more complex benchmarks, JMH's Blackhole can be used to consume results.

JMH dependencies must be declared and the benchmark project configured per JMH guidelines. Do not run a benchmark method like an ordinary Java program with a single nanoTime measurement in place of a proper harness.

JMH is suitable for microbenchmarks. It does not automatically simulate fast sources, full queues, networking, backpressure, or sinks of a distributed pipeline; those scenarios require component or end-to-end load tests.
## 15. Instrumenting Stages with Metrics and Histograms

Benchmarks answer questions in test environments. Metrics reveal how the pipeline actually behaves in production.

Each stage should have at minimum:
- Input record rate.
- Output/completion record rate.
- Service-time histogram.
- Error and retry counts.
- Active tasks and queue depth.
- Queue bytes and oldest item age.
- In-flight count.
- Backpressure/rejection state.

With Micrometer, service duration and completed record counts can be recorded as follows:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

final class StageMetrics {
    private final Timer duration;
    private final Counter completed;

    StageMetrics(MeterRegistry registry, String stageName) {
        this.duration = Timer.builder("dataflow.stage.duration")
            .description("Time spent processing one record")
            .tag("stage", stageName)
            .publishPercentileHistogram()
            .register(registry);

        this.completed = Counter.builder("dataflow.records.completed")
            .tag("stage", stageName)
            .register(registry);
    }

    void recordProcessed(Runnable operation) {
        duration.record(() -> {
            operation.run();
            completed.increment();
        });
    }
}
```

Timer records count and duration; percentile histograms allow backends to compute quantiles from exported buckets. For asynchronous operations, do not stop the timer immediately after creating a CompletableFuture. Finish the measurement inside a completion callback when the stage actually finishes, and ensure the callback runs exactly once for both success and failure.

Example PromQL for a histogram metric exported following Prometheus conventions:

```promql
histogram_quantile(
  0.99,
  sum by (le, stage) (
    rate(dataflow_stage_duration_seconds_bucket[5m])
  )
)
```

Completion throughput by stage can be observed with:

```promql
sum by (stage) (rate(dataflow_records_completed_total[1m]))
```

Actual metric names may be normalized by the registry/exporter. Verify exported metric names and buckets in the running environment.

### 15.1. Measuring End-to-End Latency

Measure time from source accepted to sink commit. For asynchronous pipelines, propagate a correlation ID or trace context across stages to stitch spans together. Do not use wall-clock timestamps across unsynchronized hosts to compute duration.

### 15.2. Metric Cardinality

Do not put record IDs, customer IDs, or unbounded values into metric tags. High cardinality increases memory usage and storage costs in the monitoring system. Use tags with small value sets such as stage, outcome, or region; use traces/logs for per-record identifiers.

### 15.3. Histograms and Buckets

Choose buckets concentrated around SLA thresholds and the tail regions you need to observe. If buckets are too sparse, estimated p99 can be inaccurate. If buckets are too dense across many labels, metrics cost increases.

## 16. Open-Loop and Closed-Loop Load Testing

How load is generated affects observed latency.

**Closed-loop load:** a virtual user sends the next request only after the previous request finishes. When the system slows down, the sending rate automatically drops. This easily models clients waiting for responses, but it can hide overload because the offered rate drops as latency rises.

**Open-loop load:** the generator emits requests according to a schedule or target rate, independent of previous request completion times. This is suitable for testing systems when the source rate is fixed and can exceed capacity.

Both models are useful. Choose based on real producer behavior and explicitly report the offered rate.

### 16.1. Coordinated Omission

If a load generator only emits a new request after the previous one completes, stalls in the system can cause the generator to pause sending. The latency histogram then misses requests that should have been sent while the system was slow. This phenomenon is called coordinated omission.

To avoid underestimating tail latency:
- Use open-loop or scheduled arrivals when the real workload emits at a fixed rate.
- Record latency relative to when the request was scheduled to be sent, not only when the generator finally managed to send it.
- Choose a load testing tool that supports appropriate correction.
- Report offered, accepted, and completed rates together.

Do not apply correction mechanically to genuinely closed-loop workloads; the load model should reflect how production clients generate requests.
## 17. Hypothesis-Driven Throughput and Latency Optimization

Performance optimization should start with measurements and a concrete hypothesis. For example: the queue before enrich grows because there are only two workers, or p99 rises because the database connection pool is exhausted. Then change a controlled group of variables and re-measure on the same workload.

Process:
1. Save a baseline including throughput, p50/p95/p99, queue depth/age, CPU, heap, GC, network, and error rate.
2. Identify the stage or resource with bottleneck evidence.
3. Write a hypothesis about the cause and expected metric changes.
4. Change one parameter or one related group of changes.
5. Re-run the same workload with the same warm-up and measurement durations.
6. Compare throughput, tail latency, errors, and correctness.
7. Keep the change only if improvement is meaningful and does not violate other SLOs.

Do not optimize a single metric in isolation. Increasing throughput by dropping records or skipping validation is not a valid optimization if the contract requires complete data and proper checks.

### 17.1. Batch Size

Batching groups multiple records into a single I/O operation or downstream call, reducing per-record overhead. However, larger batches can:
- Increase wait time to accumulate a full batch.
- Increase in-flight memory.
- Increase retry cost if a batch fails.
- Increase tail latency for the first record in a batch.
- Cause a hot partition or key to hold resources longer.

Measure multiple batch sizes alongside flush intervals. Observe throughput, p95/p99, batch fill ratio, and memory.

### 17.2. Queue Capacity

Larger queues absorb bursts longer, but they can hold more data and lengthen queueing delays. Smaller queues detect overload earlier and trigger backpressure/rejection sooner.

Do not increase queue capacity merely to keep queue depth from hitting thresholds. If long-term arrival rate exceeds service capacity, a larger queue only delays filling up and can worsen latency.

### 17.3. Serialization, Payloads, and Copying

If profiling shows heavy CPU usage in parsing/serialization or memory bandwidth limits, examine formats, schemas, compression, and payload copies. Compression can reduce network/disk bytes but consumes CPU. Net benefit depends on payloads, CPU headroom, and the current bottleneck.

### 17.4. Caching and Locality

Caching can reduce latency for repeatedly accessed data. Benchmarks must use cache hit/miss ratios close to production. If keys are skewed, one partition can run hotter than others even when overall average throughput looks fine.
## 18. Example Analysis of a Slow Pipeline

Suppose a pipeline receives 4,000 events/s. The graph has three main stages: validate, enrich, and write. After running a steady-state load test, we obtain illustrative metrics:

| Stage | Input rate | Completion rate | Mean service time | p99 service time | Queue age p95 |
|---|---:|---:|---:|---:|---:|
| Validate | 4,000/s | 4,000/s | 0.4 ms | 1.2 ms | 3 ms |
| Enrich | 4,000/s | 2,600/s | 2.8 ms | 90 ms | 1.8 s |
| Write | 2,600/s | 2,600/s | 1.1 ms | 4 ms | 20 ms |

Observations:
- Validate keeps up with the source; its queue is small.
- Enrich completes only 2,600 events/s while receiving 4,000 events/s.
- Queue age before or inside enrich climbs high.
- Write handles the rate provided by enrich, so it is not yet the main bottleneck.

Hypotheses to test:
- Enrich calls an external API with high tail latency.
- Enrich's connection pool lacks capacity.
- Certain keys or large records cause skew.
- Workers block on I/O or use an unsuitable executor.
- Retries cause some records to be processed multiple times.

Do not immediately add more workers. First measure connection wait time, API latency, retry counts, and active tasks. If the API is the limit, adding workers may only increase concurrent requests and timeout rates.

A next experiment could cache cacheable enrichment data, or batch API calls if the endpoint supports it. After each change, re-measure throughput, p99, error rate, and queue age to confirm the bottleneck is actually reduced.

## 19. Capacity Planning and Headroom

Capacity planning estimates the load a pipeline can handle under normal conditions and during fluctuations.

For each stage, record:
- Service capacity at the chosen concurrency.
- Target throughput.
- Utilization at target load.
- Queue capacity in records and bytes.
- Burst size and burst duration.
- p95/p99 latency.
- Downstream limits such as API quotas, database connections, and disk bandwidth.

Headroom is the spare capacity margin between target load and measured capacity. Do not design normal workloads to run perpetually near 100% utilization because bursts, variance, and dependency errors will quickly cause queues to grow.

### 19.1. Capacity of a Multi-Stage Pipeline

If all records must pass through sequential stages and there is no semantics-changing buffering/dropping, maximum throughput is bounded by the stage with the lowest capacity. For mandatory parallel branches, the capacity of the slowest branch can limit the join point.

If partitioned, examine both total capacity and per-partition capacity. One hot partition can bottleneck while other partitions remain idle.

### 19.2. Burst Capacity

Calculate how long queues can absorb bursts based on free slots and the difference between arrival rate and departure rate. Also identify where the source will hold data during sustained backpressure: client retries, broker, durable log, or upstream queue.

### 19.3. SLOs Must Bind to Boundaries

Example SLOs can include:
- Minimum completion throughput at a defined load.
- p95/p99 end-to-end latency.
- Maximum error or rejection rate.
- Backlog drain time after a burst.
- Zero loss of records confirmed as accepted.

SLOs must state the workload, measurement window, and boundary. The phrase "latency under 100 ms" is unclear without knowing whether it measures from source accepted to sink commit or merely the service time of a single Processor.
## 20. Reading Performance in CompletableFuture and Reactive Streams

These two abstractions represent work differently, so measurement points must differ accordingly.

### 20.1. CompletableFuture

A CompletableFuture chain can create multiple continuations and submit tasks to executors. When latency increases, distinguish:
- Time a task waits in the executor queue.
- Time a task executes.
- Time waiting on external I/O.
- Time a continuation waits for an upstream dependency to finish.
- Time the caller waits for the final future.

Do not measure the whole chain and guess which stage is slow. Attach timers at each stage and measure queue/executor metrics separately. If a continuation uses thenApplyAsync with a specific executor, record that executor to analyze queue wait.

Blocking operations like join or get inside a worker can hold a thread while waiting for another future. If all workers block waiting for tasks that need to run on the same pool, throughput can collapse due to thread starvation. Use thenCompose to chain asynchronous dependencies when appropriate, and avoid putting blocking I/O on pools meant for CPU-bound work.

### 20.2. Reactive Streams

With Reactive Streams, observe demand, prefetch, buffers, and in-flight item counts between operators. Large prefetch can boost throughput for some workloads, but it also increases memory usage and time spent waiting in buffers.

Measure:
- Number of items requested.
- Number of items actually emitted and consumed.
- Queue/buffer occupancy.
- Processing time per operator.
- Frequency of downstream demand requests.
- Cancellations, errors, and retries.

Backpressure ensures the producer respects demand; it does not replace measuring operator latency and capacity. A slow operator can still be a bottleneck even when buffers are properly bounded.

### 20.3. Garbage Collection and Allocation

High allocation can cause frequent GC runs or long pauses. When p99 spikes periodically, compare latency histograms with GC pauses, allocation rates, and heap occupancy. Do not conclude GC is the cause merely from seeing a concurrent pause; use traces or profiling to link the event to the affected stage.

### 20.4. CPU, I/O, and Locks

Use a profiler to distinguish CPU hot paths from time threads spend blocked. Low CPU with high latency can indicate I/O wait, lock contention, queue wait, or thread starvation. High CPU is not necessarily bad if throughput scales accordingly and tail latency stays within SLO.


## 21. Common Mistakes When Measuring Performance

**Measuring only source throughput.** A fast source does not mean the sink finishes fast. Always measure completion rate at the final boundary.

**Reporting only average latency.** The mean can hide p95/p99 and unusually slow runs. Use histograms and percentiles.

**Mixing queueing delay with service time.** Optimizing stage code will not solve queue backlogs if workers or downstream are the bottleneck.

**Benchmarking right at JVM startup.** Results are skewed by class loading, JIT, and initialization. Include a separate warm-up.

**Using a single run.** CPU, GC, and OS noise can skew results. Repeat runs and report dispersion.

**Using overly small or uniform data.** Cache hits and tiny payloads can make benchmarks far removed from production.

**Using closed-loop to simulate a fixed-rate source.** The generator slows down when the system slows and can mask tail latency. Choose the load model based on real source behavior.

**Adding workers without measuring dependencies.** This can overload databases/APIs and increase timeouts and contention.

**Growing queues to hide overload.** Backlogs and latency are only delayed; long-term capacity does not increase.

**Ignoring correctness when optimizing.** Dropping records, skipping validation, or altering ordering can improve throughput numbers while breaking the contract.

**Using metric tags with unbounded cardinality.** Record IDs or customer IDs bloat metrics memory and storage.

**Adding per-stage p99s to infer end-to-end p99.** The percentile of a sum must be measured directly over the same request/trace.
## 22. Practice Exercise: Finding the Bottleneck in a Three-Stage Pipeline

### Context

A pipeline receives events from a source, validates records, enriches via an API, and writes to a sink. The source can emit 3,000 events/s. Queues before each stage have bounded capacity. Enrich calls a service with variable latency.

### Tasks

1. Draw the graph source → validate → enrich → sink.
2. Attach input rate, completion rate, and service-time histogram metrics to each stage.
3. Record queue depth, queue bytes, oldest item age, and in-flight count.
4. Run a baseline at 500 events/s, then step up to 1,000, 2,000, and 3,000 events/s.
5. At each load level, run warm-up and measure steady state for a fixed duration.
6. Record p50, p95, p99, completion throughput, error rate, and resource utilization.
7. Increase enrich latency in the test environment to observe queues and tail latency.
8. Check whether the source experiences backpressure, rejections, or continuous queue growth.
9. Increase enrich concurrency by one step and re-measure.
10. Try batch API calls or caching if the dependency supports it, then re-measure on the same workload.
11. Compare correctness, throughput, p99, and backlog drain time before and after optimization.

### Results Table to Complete

| Offered rate | Completion rate | p50 | p95 | p99 | Queue age p95 | Error rate |
|---:|---:|---:|---:|---:|---:|---:|
| 500/s |  |  |  |  |  |  |
| 1,000/s |  |  |  |  |  |  |
| 2,000/s |  |  |  |  |  |  |
| 3,000/s |  |  |  |  |  |  |

### Analysis Questions

- At which load level does completion rate start falling behind offered rate?
- Which queue grows fastest?
- Does p99 rise before or after queue age increases?
- Is enrich limited by service time, API quota, or connection pool?
- Does increasing concurrency improve throughput, and how does p99 change?
- Is there enough headroom to absorb bursts?
- After reducing load, how long does the backlog take to drain?
- Does the optimization change loss, duplicates, ordering, or error rate?

Do not fill fabricated numbers into the table as experimental results. Record exact configuration, workload seed, and run timestamp for reproducibility.
## 23. Pipeline Performance Evaluation Checklist

1. **Boundary:** From which start point to which end point are throughput and latency measured?
2. **Throughput:** Are offered, accepted, and completed rates distinguished?
3. **Latency:** Are both end-to-end and per-stage latencies measured?
4. **Service time:** Is it separated from queueing delay?
5. **Variance:** Are histograms, standard deviation, or CV collected?
6. **Tail:** Are p95/p99 and p99.9 tracked where appropriate?
7. **Little’s Law:** Do count, throughput, and time share the same boundary?
8. **Queue:** Are depth, bytes, and oldest age tracked?
9. **Bottleneck:** Is the capacity-limiting stage identified by measurements?
10. **Concurrency:** Does adding workers improve throughput without hurting tails?
11. **Executor:** Are queue wait and service time measured separately?
12. **Reactive demand:** Are prefetch and in-flight buffers within budget?
13. **JVM:** Have warm-up, JIT, allocation, and GC been accounted for?
14. **Benchmark:** Are workload, payloads, and key distributions representative?
15. **Load model:** Does open-loop or closed-loop match the real producer?
16. **Coordinated omission:** Could the load generator hide tail latency?
17. **Repeatability:** Are there warm-ups, multiple runs, and a baseline?
18. **Correctness:** Are output, loss, duplicates, and ordering still valid?
19. **Capacity:** Do stages have enough headroom for bursts and variance?
20. **SLO:** Do throughput, latency, error rate, and recovery have clear boundaries?
21. **Optimization:** Does every change have a hypothesis and before/after measurements?
22. **Observability:** Are metric cardinality and histogram buckets controlled?

Throughput shows how much data a pipeline completes per unit of time; latency shows how long a record has to wait; variance shows how stable that time is. When queues approach saturation, service-time fluctuations can amplify queueing delay and tail latency. Measuring at the right boundaries, using Little’s Law to cross-check counts, rates, and times, inspecting histograms and individual stages, and benchmarking with representative workloads will locate bottlenecks with evidence. Optimizations only matter when throughput, p95/p99, resource usage, and correctness all meet the pipeline's goals.