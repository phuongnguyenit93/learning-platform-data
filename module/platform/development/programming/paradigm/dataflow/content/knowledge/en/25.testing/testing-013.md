# Separating Correctness Testing from Performance Testing

A dataflow transformation can return the exact right result in a single run yet still bog down the system when thousands of packets arrive concurrently. Conversely, a high-throughput pipeline can still drop, duplicate, or corrupt data. Therefore, correctness testing and performance testing must answer two distinct sets of questions, each with its own goals, workloads, and evaluation criteria.

**Correctness testing** verifies logic and contracts: given an input, are outputs, errors, ordering, identity, and state right? **Performance testing** measures how the system handles a workload under defined conditions: what throughput is achieved, how latency is distributed, whether queues grow, how resources are consumed, and whether the system remains stable as load rises.

Both forms of testing complement each other. Performance tests should still monitor received/sent packet counts, errors, and dropped data to avoid measuring a system that runs fast merely by skipping work. However, correctness assertions must never be replaced by arbitrary timing thresholds inside unit tests.

This lesson belongs to the **Testing** chapter of the **DATAFLOW_PROGRAMMING** module. It distinguishes functional/result testing from performance testing; explains microbenchmarks, component benchmarks, and load/stress/soak/spike/capacity testing; covers building representative workloads for dataflow graphs; measures throughput, latency percentiles, queue/backpressure, and resource pressure; establishes baselines and reproducible environments; and addresses result analysis and profiling. The Java 17 examples use JMH to measure an isolated computation while showing how to bring that same logic into pipeline-level load tests.

## 1. Two distinct testing goals

| Aspect | Correctness testing | Performance testing |
| --- | --- | --- |
| Question | Does the result conform to the contract? | How fast and stably does the system handle load? |
| Input | Datasets with explicit expected results | Workloads modeling volume, rate, bursts, and concurrency |
| Output | Values, errors, ordering, state | Throughput, latency, resource usage, queue pressure |
| Runtime | Usually short and deterministic | Includes warmup, measurement windows, and repeated runs |
| Environment | Can run inside regular unit tests | Needs a controlled and documented environment |
| Outcome | Pass/fail via assertions | Measurements, distributions, baselines, and operational thresholds |
| Tools | JUnit, assertions, test fixtures | JMH, load generators, profilers, metrics |

### 1.1. Correctness testing

For a transformation `normalizeOrder`, tests can verify:
- `orderId` is trimmed.
- Currency is normalized.
- Line items retain their exact order.
- Null required fields produce errors per contract.
- Inputs are not mutated.
- Same inputs and dependency snapshots yield identical outputs.

These assertions do not need to measure how many microseconds the function took. If a test both verifies outputs and asserts execution under a tiny time threshold, outcomes fluctuate due to JVM warmup, garbage collection, CPU scheduling, or busy CI machines.

### 1.2. Performance testing

Performance tests run clearly defined workload scales and distributions. They measure:
- How many packets or bytes are processed per second.
- Latency of a packet from source to sink.
- Whether P95/P99 climb sharply as load grows.
- Whether queues stay full or grow in depth.
- Whether executors, CPU, heap, GC, and connection pools saturate.
- Whether errors, retries, rejections, or drops occur.

Performance tests can check aggregate invariants—such as output packet count matching input packet count after accounting for intentional filters. Detailed expected values for individual cases belong in correctness tests.

### 1.3. Why not combine them into one test?

A test can fail because:
- Output is wrong due to a transformation bug.
- Output is right yet slow due to queueing.
- Output is right at low load yet bugs out under high concurrency.
- Throughput is high because the sink drops packets.
- Average latency looks good while P99 is terrible.
- Target load is never reached because the load generator itself bottlenecked.

Separating goals isolates failure domains. When correctness tests fail, fix logic or contracts. When performance tests regress, inspect workloads, scheduling, queues, allocations, I/O, and resource contention.

## 2. Performance test layers

No single benchmark represents every aspect of a system.

| Test type | Scope | Primary question |
| --- | --- | --- |
| Microbenchmark | One small function/operation | How much time does a single computation or transform cost? |
| Component benchmark | One component or operator | At what rate does a component process packets? |
| Pipeline benchmark | An in-process graph segment | What is the cost of packet handoff and stage coordination? |
| Load test | System under target load | Are SLOs met at expected load? |
| Stress test | Increasing load past target | Where is the saturation point and how does it degrade? |
| Soak/endurance test | Sustained load over long duration | Are there leaks, queue buildup, or degradation? |
| Spike test | Sudden load surge | How does the system absorb bursts and recover? |
| Capacity test | Controlled load ramp | What is max capacity before violating SLOs? |
| Scalability test | Varying resources/nodes | Does adding resources improve throughput proportionally? |

### 2.1. Microbenchmarks

Microbenchmarks measure small operations, such as:
- Parsing or normalizing a record.
- Summing a batch.
- Serializing a packet.
- Looking up keys in a map.
- Converting an object into an event.

Microbenchmarks help compare A/B implementations and quantify function costs. They cannot represent end-to-end latency because they exclude queues, scheduling, networks, storage, and contention.

### 2.2. Component benchmarks

Measure one operator together with its adapters and serialization—for example, benchmarking `OrderEnricher` taking packets from an input port and emitting to an output port.

This scope surfaces:
- Encode/decode overhead.
- Per-packet allocations.
- Buffer handoffs.
- Lock contention.
- Callback dispatch overhead.

Specify explicitly whether a component benchmark includes queues or calls methods directly.

### 2.3. Pipeline benchmarks

Measure a graph segment such as `source -> map -> filter -> aggregate -> sink`. This reveals coordination costs across stages and the effects of bounded queues.

An in-JVM pipeline benchmark still does not measure external networks or brokers. Never label it end-to-end if real connectors, persistence, and networking are excluded.

### 2.4. Load, stress, soak, and spike tests

- **Load test:** run representative workloads at expected load and verify SLOs.
- **Stress test:** push load past capacity to locate saturation points, queue runaway, rejections, and recovery behavior.
- **Soak test:** sustain load over long periods to catch memory leaks, resource leaks, state growth, GC degradation, and lingering timers.
- **Spike test:** jump abruptly from low load to heavy bursts to test admission control, buffering, and recovery.

Each test must answer a clear question. Never cite a stress test as proof that the system meets normal production SLOs.

## 3. Building representative workloads for dataflows

A single number like "1,000 packets/second" does not adequately describe a workload. Two graphs with the same input rate can behave completely differently if payload sizes, fan-out, join key skew, or sink latencies differ.

A workload should specify at least:

| Attribute | Example |
| --- | --- |
| Arrival rate | 5,000 events/second |
| Concurrency | 100 in-flight requests |
| Payload size | 1 KB median, 64 KB P99 |
| Distribution | 80% small records, 20% large records |
| Key distribution | Uniform or several hot keys |
| Fan-out | Each input emits 1–4 outputs |
| Filter ratio | 15% of packets dropped |
| Join ratio | 90% of events have matching records |
| Sink latency | Median 5 ms, tail 100 ms |
| Error rate | Simulated transient error rate |
| Burst | 3x arrival rate for 10 seconds |
| Duration | 30 minutes load, 4 hours soak |

These figures are illustrative. Real workloads must reflect the traffic profiles, SLOs, payload distributions, and downstream behavior of the system under evaluation.

### 3.1. Input rate vs. processing rate

Distinguish:
- **Offered rate:** rate the load generator/source attempts to send.
- **Accepted rate:** rate at which the system admits packets.
- **Completed rate:** rate at which packets finish at the sink.
- **Dropped/rejected rate:** packets dropped or rejected per policy.
- **Backlog growth:** whether waiting packets increase or decrease over time.

Reporting only the accepted rate can make a system look fast even while queues grow steadily and the sink falls behind.

### 3.2. Workloads must preserve semantics

When benchmarking a filter, record the drop ratio. When benchmarking fan-out, record average outputs per input. When benchmarking joins, record key cardinality, match ratios, and state retention.

Never compare two implementations doing different amounts of work. For example, if implementation B skips validation or reduces fan-out, higher throughput does not prove it optimizes the same behavior.

### 3.3. Payload size and key skew

Larger payloads increase:
- Serialization/deserialization time.
- Network bytes.
- Memory allocations.
- Buffer footprints.
- GC pressure.

Key skew makes one partition or worker hotter than the rest. Uniformly distributed workloads can hide per-key bottlenecks. Include both uniform distributions and realistic skewed distributions.

## 4. Metrics to measure

### 4.1. Throughput

Throughput is completed work per unit of time.

\[
throughput = \frac{completedItems}{measurementDuration}
\]

Units should be explicit:
- Events/second.
- Records/second.
- Batches/second.
- Bytes/second.
- Orders/second.

Never write "throughput = 10,000" without units, measurement duration, and scope.

### 4.2. Latency

Latency is the time an item takes from a chosen start point to a chosen completion point.

Specify:
- Is the start timestamp recorded at the source, on enqueue, or when the consumer begins?
- Is the end timestamp recorded after transformation, after persistence, or after ACK?
- Does it include queue wait time?
- Does it include retries?

For end-to-end latency, record start at ingress and end at the completion boundary users or downstream actually care about.

### 4.3. Percentiles matter more than averages alone

Latency distributions are typically right-skewed. Averages can look healthy even when a small fraction of requests are painfully slow.

| Metric | Interpretation |
| --- | --- |
| P50 | Median; half of requests are faster than or equal to this |
| P90 | 90% of requests are faster than or equal to this |
| P95 | 95% of requests are faster than or equal to this |
| P99 | 99% of requests are faster than or equal to this |
| P99.9 | High tail, sensitive to outliers and abnormal load |
| Max | Slowest observed; easily skewed by a single outlier |

For instance, `P50 = 8 ms`, `P99 = 420 ms` means most requests are fast while tail latency is very slow. Never claim latency SLOs pass based on averages alone.

### 4.4. Queues and backpressure

Monitor:
- Queue depth per connection.
- Queue bytes.
- Time packets spend waiting in queues.
- Producer block/suspend counts.
- Reject/drop/spill counts.
- In-flight packets outside queues.
- Time from downstream slowdown to source throttling.

Steady queue growth under steady load signals processing capacity is below offered load. Huge buffers delay symptoms of overload without eliminating them.

### 4.5. Resource metrics

Measure simultaneously:
- CPU utilization and per-core saturation.
- Heap used/committed and allocation rate.
- GC counts, pause durations, and promotion rates.
- Thread counts, active workers, and blocked times.
- File descriptors, sockets, and connection pools.
- Network bytes/packets.
- Disk throughput, IOPS, and queue depths.
- Lock contention and context switching.
- Retry, timeout, rejection, and error rates.

Higher throughput accompanied by surging allocation rates or GC pauses may reflect a partial optimization that raises overall system cost.

## 5. Little's Law and reading queues

In a stable system, Little's Law relates:

\[
L = \lambda W
\]

Where:
- \(L\): average number of items inside the system.
- \(\lambda\): average throughput.
- \(W\): average time an item spends inside the system.

For example, if throughput is 2,000 events/second and average residency time is 0.05 seconds, average in-flight events are roughly 100.

This formula sanity-checks throughput, latency, and in-flight counts. It does not determine optimal queue capacity on its own and applies only when measured over the same scope under steady-state conditions.

### 5.1. Growing backlogs mean instability

If offered rate exceeds completed rate over a sustained period, backlogs grow. A bounded queue will eventually:
- Block producers.
- Reject packets.
- Drop per policy.
- Spill to storage.
- Or pause the source.

Performance tests must record the actual policy behavior. You cannot claim stable throughput merely because producers pushed many packets into queues.

### 5.2. Measure queue wait separately from processing time

Total latency can be broken down:

\[
endToEndLatency =
queueWait + processingTime + downstreamWait
\]

If processing time is low while queue wait is high, optimizing functions helps little. If downstream wait is high, inspect pools, dependency latency, or connection limits.

## 6. Avoiding distorted measurements

### 6.1. Never assert timing in regular unit tests

Flaky example:

~~~java
@Test
void transformMustFinishWithinOneMillisecond() {
    long start = System.nanoTime();
    transform(input);
    long elapsed = System.nanoTime() - start;

    assertTrue(elapsed < 1_000_000);
}
~~~

This test is distorted by JVM compilation, GC, scheduling, CPU load, and CI environments. It is not a reliable benchmark.

Unit tests should assert outputs. Use a dedicated benchmark harness for timing and throughput.

### 6.2. Warmup and JIT compilation

Java uses JIT compilation. Early runs include class loading, interpreted execution, and compilation. Measuring a single cold run rarely reflects steady state.

Benchmarks need:
- Warmup iterations.
- Measurement iterations.
- Multiple independent JVM forks.
- Recorded JVM version and flags.
- Benchmarks that are not overly short.
- No competing benchmarks sharing the CPU simultaneously.

### 6.3. Dead-code elimination and constant folding

If a benchmark computes a result and discards it, the compiler can optimize away the unobserved work. If inputs are overly predictable constants, the JIT can aggressively specialize them and skew numbers away from real workloads.

Use state prepared outside the measurement scope, return results, or pass values to `Blackhole` when needed. Ensure benchmarks perform the actual work under test.

### 6.4. Avoid fixture creation inside measurement unless measuring allocation

If your goal is measuring a transformation, build inputs inside `@Setup`. If your goal is measuring parsing/allocation, include object construction inside the benchmark. Decide measurement scope deliberately.

### 6.5. Coordinated omission

Closed-loop load generators wait for one request to finish before sending the next. When the system slows down, the generator slows its sending rate automatically, hiding the latency users would actually experience when requests keep arriving at a fixed arrival rate.

When modeling arrival rates independent of response times, use open-loop load models or tools tracking latency relative to intended send schedules. Monitor both offered rate and completed rate.

### 6.6. The load generator must not become the bottleneck

The load generator needs enough CPU, network, and connections to sustain offered load. If the generator saturates before the SUT, measurements reflect the generator rather than the system.

Monitor CPU, memory, and network on both generators and the system under test. Heavy loads may require multiple load generators.

## 7. JMH for Java microbenchmarks

JMH (Java Microbenchmark Harness) is a specialized harness for JVM benchmarking. It manages warmup, measurement, forking, state, and result consumption to avoid common pitfalls.

JMH is well-suited for comparing:
- Two record normalization approaches.
- Two collection structures.
- Packet serialization/parsing approaches.
- An aggregate calculation.
- Allocations and throughput of a single transformation.

JMH does not replace load testing for pipelines involving queues, brokers, databases, or multiple services.

### 7.1. Benchmark structure

A basic benchmark typically uses:
- `@State`: benchmark data and dependencies.
- `@Setup`: prepare inputs prior to measurement.
- `@Benchmark`: operation to measure.
- `@Warmup`: warmup iterations.
- `@Measurement`: measurement iterations.
- `@Fork`: independent JVM processes.
- `@BenchmarkMode`: throughput or latency/time.
- `@OutputTimeUnit`: reporting unit.

### 7.2. Java 17: benchmarking an order calculation

The example below benchmarks calculating totals in minor currency units. Inputs are constructed in setup so the benchmark measures only the calculation.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode({Mode.AverageTime, Mode.Throughput})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class OrderTotalBenchmark {
    @Param({"10", "100", "1000"})
    public int lineCount;

    private List<OrderMath.Line> lines;
    private Map<String, Long> prices;

    @Setup(Level.Trial)
    public void setup() {
        List<OrderMath.Line> preparedLines = new ArrayList<>(lineCount);
        Map<String, Long> preparedPrices = new HashMap<>();

        for (int i = 0; i < lineCount; i++) {
            String sku = "sku-" + i;
            preparedLines.add(new OrderMath.Line(sku, (i % 5) + 1));
            preparedPrices.put(sku, 100L + i);
        }

        lines = List.copyOf(preparedLines);
        prices = Map.copyOf(preparedPrices);
    }

    @Benchmark
    public long calculateTotal() {
        return OrderMath.calculateTotal(lines, prices);
    }
}
~~~

JMH consumes the benchmark's return value to avoid dead-code elimination. `@Param` runs the same benchmark across multiple input sizes. `@State(Scope.Thread)` gives each worker thread isolated state; it does not simulate contention on a shared map.

### 7.3. Reading JMH results

With `Mode.AverageTime`, results represent average time per operation in the chosen unit. With `Mode.Throughput`, results represent operations per unit of time. Never confuse the two units.

When comparing A/B runs:
- Use identical JDK, flags, and hardware.
- Use identical data and parameters.
- Run multiple forks.
- Compare distributions across runs.
- Verify both implementations produce equivalent outputs with separate correctness tests.
- Store raw results alongside commits and benchmark configs.

To measure allocations or GC, enable appropriate JMH profilers such as the GC profiler. Never infer allocation rates solely from average time.

### 7.4. What JMH does not measure for you

The benchmark method above excludes:
- Queue handoffs between components.
- Runtime thread scheduling.
- Network serialization.
- Broker acknowledgements.
- Database connection waits.
- End-to-end backpressure.
- Retries or checkpoints.
- Sink durability.

To measure those costs, use component/pipeline benchmarks or load tests on the real runtime.

## 8. Designing load tests for dataflow pipelines

A good load test specifies the graph, load sources, sinks, and stop conditions.

~~~mermaid
flowchart LR
    S["Load source"] --> Q1[["Input queue"]]
    Q1 --> N["Normalize"]
    N --> F["Filter"]
    F --> E["Enrich"]
    E --> J["Join"]
    J --> A["Aggregate"]
    A --> Q2[["Output queue"]]
    Q2 --> K["Sink"]
    K --> M["Metrics"]
~~~

Specify:
- Source and partition counts.
- Instance counts per component.
- Queue capacities in packets and bytes.
- Worker counts and executor types.
- Payload size distributions.
- Fan-out/filter/join ratios.
- Sink throughput and latency.
- Retry/timeout policies.
- Warmup and measurement durations.
- Stop conditions and how to confirm all packets finished.

### 8.1. Basic load profile

| Phase | Load | Purpose |
| --- | --- | --- |
| Warmup | 10–20% of target load | Warm runtime/JIT and connections |
| Ramp-up | Gradual rise to target | Observe behavior as resource usage climbs |
| Steady load | Sustain target load | Measure SLOs and steady throughput |
| Burst | Brief sharp spike | Test buffers/admission control |
| Drain | Stop sources, await empty queues | Measure backlog drain capacity |
| Cooldown | Wait for resources to stabilize | Confirm clean system recovery |

Exclude warmup from steady-state measurements, though still report cold-start behavior if cold-start performance is a product requirement.

### 8.2. Open-loop vs. closed-loop

**Open-loop:** generators emit requests at a predetermined arrival rate without waiting for prior requests to finish. Suits continuous event streams or traffic arriving independently of response latency.

**Closed-loop:** generators maintain a fixed number of virtual users/concurrency; each user sends the next request only after the previous finishes. Suits client-bounded concurrency workloads, though offered rate drops when the system slows down.

State explicitly which model is used. Comparing two runs is valid only if load models match.

### 8.3. Checking correctness inside load tests

Even when targeting performance, track counters:
- Accepted inputs.
- Completed outputs.
- Intentionally filtered.
- Rejected.
- Failed.
- Retried.
- Duplicated (if measurable).
- Remaining in-flight at end.

After draining, verify count relationships against semantics. For example, if filtering drops 10% with zero errors/drops, output count must match kept test records. For graphs with splits/joins, check expected cardinality per operator.

## 9. Specialized dataflow workloads

### 9.1. Map/filter

Measure:
- Processing time per packet.
- Allocations per packet.
- Filtered record ratio.
- Branch condition costs.
- Payload size and schema complexity.

Keep inputs diverse enough that the JIT does not specialize to one constant value.

### 9.2. Fan-out and fan-in

Fan-out multiplies output packets by branch count. Fan-in can hold state waiting on slow branches.

Test:
- Broadcast across 1, 2, 4, 8 branches.
- One branch slower than the others.
- Out-of-order arrivals.
- Key skew.
- Join misses/late matches.
- Varying per-branch buffers.
- One branch failing or rejecting.

Measure output rates, per-branch queue depths, state memory, and tail latency.

### 9.3. Aggregate/window

Test with:
- Varying key counts.
- Window sizes and slides.
- Event-time disorder.
- Late event ratios.
- State retention.
- Checkpoint frequencies.
- Snapshot sizes.

Measure state size, checkpoint duration, restore duration, allocations, and latency when windows trigger.

### 9.4. Backpressure and slow sinks

Intentionally make the sink slower than the source:
- Observe how queue depth grows.
- Confirm whether the source pauses/throttles.
- Measure producer blocking durations.
- Confirm memory never grows unboundedly.
- Measure drain time once the sink recovers.
- Verify drops/rejections match policy.

This is one of the most important workloads for streaming pipelines. Benchmarks where every stage runs at identical speeds rarely expose backpressure bugs.

## 10. Baselines and regression thresholds

Performance regression tests compare current results against a baseline measured in an equivalent environment.

Baselines should capture:
- Git commit/build ID.
- JDK/vendor/version.
- JVM flags and heap limits.
- OS/kernel/container limits.
- CPU model/core count.
- Memory limits.
- Dataset/workload version.
- Load model and offered rate.
- Warmup/measurement durations.
- Raw latency histograms.
- Throughput, error rates, and resource metrics.

### 10.1. Setting grounded thresholds

Do not use a blanket threshold like "every test must run under 10 ms." Each measurement has different scope and noise.

Base thresholds on:
- Product SLOs.
- Stable baselines.
- Run-to-run variance.
- Operationally meaningful deltas.
- Headroom needed for peak traffic.

For example, a policy might alert if throughput drops over 8% or P99 rises over 15% compared to baseline across repeated equivalent runs. These numbers are illustrative, not universal defaults.

### 10.2. Avoiding false positives in CI

Shared CI runners experience CPU contention and noisy neighbors. Mitigate false positives:
- Run correctness tests on normal CI.
- Run microbenchmark regressions on dedicated stable runners.
- Repeat benchmarks and compare medians/distributions.
- Set thresholds wider than natural noise.
- Archive raw results for inspection.
- Do not fail builds on a single noisy short run without confirmation policies.

### 10.3. Comparing apples to apples

Never compare:
- A function microbenchmark against end-to-end pipeline latency.
- Average time against P99.
- Offered rate against completed throughput.
- A 1 KB payload against a 64 KB payload.
- Cold-start against steady-state.
- One thread against 32 workers.
- Results across unnormalized machine configurations.

## 11. Bottleneck analysis and profiling

Metrics reveal symptoms; profilers locate root causes.

| Symptom | What to inspect |
| --- | --- |
| CPU near 100%, flat throughput | Hot methods, serialization, hashing, contention |
| Low CPU, high latency | I/O waits, queue waits, locks, or connection pools |
| Continuously rising queues | Consumer capacity below arrival rate |
| Growing GC pauses | Allocation rate, retained objects, buffer sizes |
| One slow partition | Key skew, hot keys, uneven partitioning |
| P99 rising while P50 stays flat | Tail dependencies, retries, lock contention, GC |
| Many blocked threads | Blocking I/O, monitor contention, bounded pool starvation |
| Growing pending connections | Pool size, leaked response bodies, downstream latency |
| Throughput degrading over time | Memory leaks, state growth, GC degradation, resource leaks |

JVM profiling tools include Java Flight Recorder, Java Mission Control, async-profiler, GC logs, and thread dumps. Pick tools matched to the question; avoid heavy profiling during official benchmark runs if profiler overhead skews the workload.

### 11.1. Evidence-driven optimization

Workflow:
1. Identify the violated metric.
2. Locate the involved stage/queue/dependency.
3. Use a profiler or trace to pinpoint costs.
4. Change one variable at a time.
5. Re-run correctness tests.
6. Re-run the exact same performance workload.
7. Compare throughput, latency, resources, and errors.
8. Keep the change only if it yields meaningful gains without breaking semantics.

Never optimize a microbenchmark and assume end-to-end throughput scales proportionally.

## 12. Java 17: separating correctness tests and benchmarks

A calculation can be verified with JUnit and timed with JMH.

**Correctness test** asserts expected values:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderTotalTest {
    @Test
    void calculatesTotalInMinorUnits() {
        var lines = List.of(
            new OrderMath.Line("sku-a", 2),
            new OrderMath.Line("sku-b", 3)
        );
        var prices = Map.of(
            "sku-a", 125L,
            "sku-b", 80L
        );

        assertEquals(490L, OrderMath.calculateTotal(lines, prices));
    }
}
~~~

**Benchmarked function** runs the same logic without assertions or manual timers:

~~~java
import java.util.List;
import java.util.Map;

public final class OrderMath {
    private OrderMath() {}

    public record Line(String sku, int quantity) {}

    public static long calculateTotal(
            List<Line> lines,
            Map<String, Long> prices) {
        long total = 0;

        for (Line line : lines) {
            Long unitPrice = prices.get(line.sku());
            if (unitPrice == null || line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }

            total = Math.addExact(
                total,
                Math.multiplyExact(unitPrice, line.quantity())
            );
        }

        return total;
    }
}
~~~

In a real project, place `OrderMath` in main sources, JUnit tests in the test source set, and JMH benchmarks in a separate benchmark source set/module. Notice the test calls the exact `OrderMath` being benchmarked rather than duplicating a separate implementation in tests.

### 12.1. Interpreting measurement scope accurately

The JUnit test confirms the total is 490 minor units. JMH measures latency or throughput of `calculateTotal` across varying line counts. Even when JMH shows one implementation is faster, correctness tests must confirm both implementations yield identical outputs across boundaries and invalid inputs.

### 12.2. From microbenchmark to pipeline test

After benchmarking functions, measure a pipeline with queues and workers:
- Source emits packets at an arrival rate.
- Workers invoke `OrderMath.calculateTotal`.
- Queues have fixed capacities.
- Sink counts outputs and checks checksums/counts.
- Metrics record offered/completed rates, latency histograms, and queue depths.

Pipeline numbers include scheduling, queue handoffs, and concurrency. They answer a different question than JMH microbenchmarks.

## 13. Writing performance test reports

A concise, useful report includes:

| Section | Content |
| --- | --- |
| Objective | SLO or hypothesis under test |
| Build | Commit/build ID |
| Environment | JDK, CPU, memory, containers, and JVM flags |
| Workload | Payloads, rates, concurrency, fan-out, key distribution |
| Test profile | Warmup, ramp-up, steady, burst, drain |
| Correctness | Input/output/error/retry/drop counts |
| Performance | Throughput, P50/P95/P99, queue wait |
| Resources | CPU, heap, allocations, GC, threads, connections |
| Findings | Observed bottlenecks |
| Comparison | Baseline and deltas |
| Limitations | Aspects outside test scope |

Attach raw results, histograms, and run configs so others can reproduce findings. Simply stating "20% faster" without workload, hardware, and scope has little review value.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Asserting timings in unit tests | Flaky tests tied to environment | Use a dedicated benchmark harness |
| Reporting only average latency | Hides tail latency | Report P50/P95/P99 |
| Measuring only producer submit rate | Unknown how much the sink actually finishes | Measure completed throughput and backlog |
| Skipping warmup/forks | Measurements skewed by JIT | Configure JMH properly |
| Benchmarking constant inputs | JIT optimizes unlike real workloads | Use state and diverse inputs |
| Discarding benchmark return values | Dead-code elimination | Return values or use `Blackhole` |
| Unintended fixture allocation inside measurement | Measures setup overhead | Prepare in `@Setup` or measure allocations explicitly |
| Running closed-loop while assuming open-loop | Hides latency when system slows | Document load model |
| Saturated load generator | Benchmarks generator instead of SUT | Monitor and scale generators |
| Workloads lacking key skew | Misses hot partitions | Use realistic distributions |
| Oversized buffers | Masks backlogs and bloats memory | Measure queue depth/bytes and latency |
| Optimizing one function and extrapolating to whole graph | Ignores queues/network/I/O | Benchmark components and end-to-end |
| Comparing single runs | Easy to misread noise | Repeat runs and save raw data |
| High performance without loss checks | System may be dropping packets | Reconcile counts/checksums/errors |

## 15. Pre-run checklist for performance tests

**Goals and workload**
1. Have primary metrics been chosen: throughput, latency, or capacity?
2. Are SLOs and representative workloads defined?
3. Are payload sizes, distributions, fan-out, key skew, and sink behaviors documented?
4. Was open-loop vs. closed-loop chosen?
5. Are warmup, measurement, and drain durations defined?

**Environment**
6. Are JDK/JVM flags and resource limits recorded?
7. Does the load generator have sufficient capacity?
8. Are there no competing benchmarks sharing resources?
9. Are datasets and build versions pinned?

**Measurement**
10. Are both completed throughput and offered rate captured?
11. Are P50/P95/P99 and histograms captured?
12. Are queue depth/bytes, queue wait, and backpressure captured?
13. Are CPU, heap, GC, allocation, thread, and connection metrics captured?
14. Are error/retry/reject/drop counters captured?

**Correctness**
15. Are output counts/checksums verified per contract?
16. Are duplicates/dropped packets detected?
17. Was behavior reconciled before and after optimization?
18. Is the correctness suite kept independent of benchmarks?

## 16. Self-practice exercises

**Exercise 1 — Separating goals.**

A test verifies `normalizeOrder` returns currency `USD`, sometimes taking 5 ms and sometimes 12 ms. Should the test fail on timing?

*Hint:* No, if the test checks correctness. Measure timing in a separate stable benchmark.

**Exercise 2 — Throughput.**

A source sends 8,000 packets/second, the sink finishes 6,500 packets/second, and backlogs grow. Which throughput should be reported?

*Hint:* Report both offered rate and completed throughput; the gap shows growing backlog.

**Exercise 3 — Tail latency.**

P50 is 10 ms, P99 is 900 ms. Is average latency sufficient to pass SLOs?

*Hint:* No. Compare against the percentiles defined by the SLO and analyze the tail.

**Exercise 4 — JMH.**

A benchmark calls a function without using its return value. Why might measurements be unreliable?

*Hint:* The JIT may eliminate unobserved work. Return the value or consume it via `Blackhole`.

**Exercise 5 — Load model.**

A virtual user sends a new request only after the previous request finishes. When the server slows down, how does offered rate change?

*Hint:* Offered rate drops as response time rises; that is a closed-loop load model.

**Exercise 6 — Queues.**

Queue depth climbs steadily even though CPU is only 40%. Which areas should be inspected?

*Hint:* Consumers may be waiting on I/O, connection pools, or locks; check queue waits, downstream latency, and blocked threads.

**Exercise 7 — Soak testing.**

A pipeline runs well for 10 minutes, then P99 and GC pauses climb after 3 hours. What should you investigate?

*Hint:* Memory/retained state growth, allocations, queue accumulation, resource leaks, and GC behavior.

**Exercise 8 — A/B comparison.**

Implementation B is 15% faster than A yet skips a validation step. Can you conclude B is better?

*Hint:* No. Both implementations do not preserve identical semantics; enforce equivalent behavior before comparing performance.

## Conclusion

Correctness testing confirms transformations and graphs obey their contracts. Performance testing measures throughput, latency, resource utilization, and stability under specified workloads. Never use arbitrary timing thresholds inside unit tests as a substitute for benchmarking.

Use JMH for small JVM measurements; use component, pipeline, and load tests to measure queues, scheduling, I/O, backpressure, and end-to-end behavior. Workloads must faithfully reflect payloads, arrival rates, fan-out, key skew, and sink latencies. Report both offered and completed rates, latency percentiles, backlogs, errors, and resource metrics to know how much real work the system handles and how much headroom remains.
