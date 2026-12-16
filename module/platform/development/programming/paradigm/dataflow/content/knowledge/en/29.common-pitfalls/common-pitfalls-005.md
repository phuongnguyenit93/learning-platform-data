# Confusing Fixed Token Rates with Fixed Execution Time

In dataflow programming, a token is a unit of data traveling along edges connecting actors or nodes. A graph may specify that each actor firing consumes and produces a fixed number of tokens. A system may also be measured by throughput, such as 1,000 tokens per second. Both describe data quantities and data transfer rates; neither automatically guarantees that each processing step takes a fixed amount of time.

This misconception easily leads to misdesigned schedulers, buffers, and capacity plans. An actor may always receive exactly 2 tokens and emit exactly 3 tokens per firing, while its processing time still varies with token content, CPU, cache misses, I/O, locks, garbage collection, or executor load. Conversely, an actor with relatively stable processing time can still exhibit fluctuating throughput if data arrives in bursts or the scheduler does not allocate CPU evenly.

This lesson distinguishes **token rate, production/consumption rate, service time, latency, and throughput**; explains Synchronous Dataflow (SDF), token balance equations, and firing schedules; analyzes queueing, concurrency, backpressure, and real-time scenarios; and demonstrates in Java 17 how to measure per-firing execution time instead of inferring it from token rates.

## 1. Token Rate Is Not Execution Time

First, let us align on terminology. In this lesson, a token is a unit of data on a graph edge—such as an event, record, message, or sample. It is not a token of a text-generation model.

Four quantities are frequently mixed up:

| Quantity | Meaning | Typical unit |
| --- | --- | --- |
| Production/consumption rate | Number of tokens an actor produces or consumes in a single firing | tokens/firing |
| Token throughput | Number of tokens passing through an edge or node per unit of time | tokens/s |
| Service time / execution time | Time an actor spends executing one firing | ms/firing |
| Latency | Time a token or request takes from start milestone to completion milestone | ms/token or ms/request |

For example, suppose an actor has the contract:

- Each firing consumes 2 tokens from input.
- Each firing produces 3 tokens to output.
- Observed throughput is 600 output tokens/s.

That information does not tell you how many milliseconds each firing takes. The actor might run 200 firings/s with an average 5 ms per firing if firings run in parallel across multiple workers. It might also run 200 firings/s with an average 5 ms service time yet significant queue wait. Measure these quantities separately.

### 1.1. Two meanings of "fixed rate"

In dataflow literature, the phrase fixed rate can refer to two different things:

1. **Fixed tokens per firing:** an actor always consumes or produces a declared token count. This is a core characteristic of Synchronous Dataflow.
2. **Fixed throughput over time:** the system is expected to process a given number of tokens per second, such as 500 tokens/s.

Tokens per firing can be fixed by the model, while actual throughput still depends on firing rate. Throughput may look steady over a measurement window without meaning every firing has identical execution time.

### 1.2. Simple example

An actor receives 2 records and emits 3 records each time:

```text
Firing 1: 2 input tokens -> 3 output tokens, execution time = 2 ms
Firing 2: 2 input tokens -> 3 output tokens, execution time = 9 ms
Firing 3: 2 input tokens -> 3 output tokens, execution time = 4 ms
```

The production/consumption rate is constant, yet execution time varies. If the three firings run sequentially, total service time is 15 ms. If they run concurrently, wall-clock time can be close to the slowest firing plus scheduling overhead, depending on worker count and resources.

## 2. What Does Synchronous Dataflow Specify?

In Synchronous Dataflow (SDF), each actor has fixed token consumption and production counts per firing. Because these numbers are declared upfront, the graph can be analyzed for balance and firing schedules.

Example:

```mermaid
flowchart LR
    A["Actor A"] -->|"produce 2 tokens/firing"| B["Actor B"]
    B -->|"produce 1 token/firing"| C["Actor C"]
```

If Actor B consumes exactly 2 tokens from A and produces 1 token for C, the graph can compute how many times each actor must fire in one cycle so tokens do not accumulate unboundedly on the edge.

SDF typically assumes graph topology and production/consumption rates remain constant within the model's scope. That assumption enables schedule and buffer analysis. It does not require an actor's execution time to stay identical across every firing.

The word synchronous in SDF describes firing semantics and declared token exchanges. It does not mean all actors finish on the same clock tick, nor that every firing's execution time is constant.

### 2.1. Token balance equation

For an edge from actor A to actor B:

- A produces \(p\) tokens per firing.
- B consumes \(c\) tokens per firing.
- In one graph iteration, A fires \(q_A\) times.
- B fires \(q_B\) times.

For zero net change in tokens after one iteration:

\[
q_A \times p = q_B \times c
\]

This is the rate balance equation. It describes token counts over one cycle, not how long A or B takes to run.

### 2.2. Repetition vector example

Suppose A produces 2 tokens per firing and B consumes 3 tokens per firing:

\[
2q_A = 3q_B
\]

A minimal positive integer solution is:

\[
q_A = 3,\quad q_B = 2
\]

In one graph iteration:

- A fires 3 times, producing 6 tokens total.
- B fires 2 times, consuming 6 tokens total.

One valid schedule for this edge, assuming sufficient initial data or no other constraints, is:

```text
A, A, B, A, B
```

Tracking token counts remaining on the edge:

| Step | Actor firing | Tokens after step |
| --- | --- | ---: |
| Initial | — | 0 |
| 1 | A | 2 |
| 2 | A | 4 |
| 3 | B | 1 |
| 4 | A | 3 |
| 5 | B | 0 |

This schedule helps determine the minimum buffer for the edge in this simple case. It does not state that A always takes 2 ms or B always takes 5 ms.

### 2.3. Token balance and time scheduling are two separate problems

SDF analysis can answer:

- How many times must each actor fire in one iteration?
- How does the token count on each edge change?
- Does a repeating firing schedule exist without deadlock?
- How much buffer capacity is needed for the chosen schedule?

To answer when an actor starts or finishes, you also need execution times, processor assignments, communication delays, scheduler policies, and timing constraints. The rate equation alone is not enough.

## 3. Deriving Token Throughput from Firing Rate

Suppose an actor:

- Produces \(p\) tokens per firing.
- Completes \(f\) firings per second.

Then output throughput is:

\[
R_{out} = p \times f
\]

If the actor produces 3 tokens per firing and completes 200 firings/s:

\[
R_{out} = 3 \times 200 = 600\ token/s
\]

If time between firings varies, the firing rate over short windows also varies. Average throughput over a long window may still remain near 600 tokens/s.

### 3.1. Service time and firing frequency

With a single sequential worker, if service time per firing is \(S\) seconds and there is no other overhead, theoretical capacity is roughly:

\[
F_{max} = \frac{1}{S}
\]

If the actor produces \(p\) tokens per firing:

\[
R_{max} = \frac{p}{S}
\]

This is theoretical capacity for one worker under simplified conditions. It excludes queueing, scheduling overhead, I/O, downstream blocking, or other limits.

If service time varies, you cannot use a single fixed value to predict every window. Mean can estimate average capacity, while p95/p99 and burst behavior remain critical for latency.

### 3.2. Multiple workers

With \(m\) independent workers capable of running the actor and no other bottlenecks, theoretical capacity can scale near \(m/S\). Yet adding workers does not guarantee linear throughput scaling:

- CPU cores are finite.
- Shared locks can serialize processing.
- Memory bandwidth or caches can bottleneck.
- External dependencies have quotas.
- Downstream may fail to keep up with outputs.
- Context switching and coordination add overhead.

## 4. What Causes Execution Time to Vary?

Even when token counts per firing stay constant, work inside a token can vary.

### 4.1. Payload and algorithms

Two records are each one token, yet payload sizes can differ. Parsing 1 KB JSON vs. 2 MB JSON does not have the same cost. One token may hold a single element while another holds a large list or nested structures.

### 4.2. Cache and memory

One firing may hit CPU cache; another causes a cache miss or page fault. Large allocations can trigger garbage collection. Execution time therefore fluctuates even with fixed token counts.

### 4.3. I/O and dependencies

An actor may query a database, call an API, or wait on disk/network. Dependency latency varies with load, connection pools, networks, and retries.

### 4.4. Contention and scheduler

Locks, shared mutable state, executor queues, thread scheduling, and CPU contention change when firings start or complete.

### 4.5. Branching and data-dependent work

One token may take a lightweight branch while another takes a heavy branch. If an actor has conditional branching, execution time depends on data even though production/consumption counts remain fixed.

### 4.6. Causes and symptoms table

| Cause | Observed symptom | What else to measure |
| --- | --- | --- |
| Large payload | Service time correlates with byte size | Payload size, allocations |
| Cache miss | Occasional firing latency spikes | Cache hit/miss, memory profile |
| Slow API/database | High stage duration, low CPU | Dependency latency, pool wait |
| Executor queue | High queue wait, stable service time | Queue depth, active workers |
| Lock contention | Throughput fails to rise with more workers | Lock profile, blocked time |
| GC pause | Multiple firings delayed together | GC pauses, allocation rate |
| Data skew | One partition slower than the rest | Per-partition rate/latency |

## 5. Distinguishing Throughput, Service Time, and Latency

A pipeline can have high throughput alongside high latency when many items are concurrent and queues are deep.

Timestamps for a single firing:

1. Enqueued: firing enters the queue.
2. Started: worker begins execution.
3. Completed: firing finishes and outputs are ready.

We have:

\[
T_{queue} = T_{started} - T_{enqueued}
\]

\[
T_{service} = T_{completed} - T_{started}
\]

\[
T_{response} = T_{queue} + T_{service}
\]

```mermaid
sequenceDiagram
    participant U as Upstream
    participant Q as Actor queue
    participant W as Worker
    participant D as Downstream
    U->>Q: enqueue firing
    Note over Q: queue wait
    Q->>W: dispatch
    Note over W: service time
    W->>D: emit output tokens
```

End-to-end latency of an event also includes time spent in preceding nodes, inter-stage queues, join waits, and sink commits. It cannot be deduced from a single node's firing rate alone.

### 5.1. Example: Same throughput, different service time

Two configurations both achieve 600 output tokens/s with an actor producing 3 tokens per firing:

| Configuration | Firings/s | Average service time | Workers |
| --- | ---: | ---: | ---: |
| A | 200 | 5 ms | 1 worker |
| B | 200 | 8 ms | 2 workers |

Configuration B can reach the same firing rate despite higher average service time thanks to more workers. The table is only an illustrative example assuming workers run independently without other bottlenecks.

### 5.2. Average service time alone is insufficient

Suppose 99 firings take 2 ms and one firing takes 500 ms. The mean can stay relatively low, yet tail latency is large. If the slow firing holds a lock or stalls a partition, it can delay many trailing tokens.

Track p50, p95, p99, max, and per-partition/key distributions when workloads exhibit tail latency.

## 6. Queueing: When Arrival Rate and Service Capacity Diverge

Let:

- \(\lambda\): arrival rate, firings arriving per second.
- \(\mu\): service capacity, firings a worker or pool can complete per second.

In a simple stable queue:

- If \(\lambda < \mu\), the system can reach steady state.
- As \(\lambda\) approaches \(\mu\), queue wait typically grows rapidly.
- If \(\lambda \geq \mu\) persists, backlog tends to grow until backpressure, rejection, or capacity exhaustion occurs.

This holds regardless of whether the per-firing production rate is fixed.

### 6.1. Example

An actor receives an average of 80 firings/s and has capacity 100 firings/s. If load rises to 120 firings/s for a sustained period, the queue grows unless throttling is applied.

If each firing produces 3 tokens, input/output token rates can be converted via tokens per firing. Still, clearly define whether queues hold firings or tokens; a single firing may consume or produce multiple tokens.

### 6.2. Little's Law

In a stable system:

\[
L = \lambda W
\]

where:

- \(L\): average number of firings in the system (waiting and/or executing).
- \(\lambda\): average firing throughput per second.
- \(W\): average time a firing spends in the system.

If on average 40 firings are in the system and the completion rate is 100 firings/s:

\[
W = \frac{40}{100} = 0.4s
\]

Average time in the system is 400 ms. This is wait time plus service time within the chosen boundary, not pure execution time.

Little's Law requires a stable system and quantities measured at the same boundary. If backlog grows continuously, do not use this formula to claim latency is stable.

## 7. Scheduling in Dataflow

A scheduler decides which actor runs, when, and on which worker. Production/consumption rates determine whether an actor has enough tokens to fire and whether a schedule is balanced. The scheduler must also consider token availability, data dependencies, worker availability, priorities/deadlines, resource affinity, backpressure, and fairness.

### 7.1. Static schedules and dynamic schedules

**Static schedules** are computed ahead of time from fixed topology and rates. They suit SDF when graphs and rates do not change, allowing prediction of firing counts, buffer occupancy, and repeating cycles.

**Dynamic schedules** decide at runtime based on token availability, workload, dependencies, or conditions. They suit graphs that change, heterogeneous inputs, or event-driven actors.

A static schedule does not make execution time constant. If actor runtime fluctuates, the schedule may need slack, deadline analysis, or worst-case execution time.

### 7.2. Token availability does not mean worker availability

An actor may have enough input tokens yet cannot run because no worker is free. Conversely, workers may sit idle while the actor lacks enough tokens to fire. Track both with separate metrics:

- Ready/eligible firing count.
- Runnable queue depth.
- Active worker count.
- Input token availability.
- Blocked/waiting reasons.

### 7.3. Buffer sizing

Rate equations and firing schedules help compute maximum tokens needed within one iteration. However, if execution times and arrival patterns vary, runtime buffers must also account for bursts, queueing, and backpressure.

Too small a buffer causes producer blocking or rejection. Too large a buffer hides overload and increases latency/memory usage.

## 8. Backpressure and Overload

If a producer creates tokens faster than a consumer processes them, the system must decide how to throttle.

Strategies:

- **Bounded queue:** cap waiting tokens/firings.
- **Demand-based flow control:** consumer requests how many tokens it can handle.
- **Blocking backpressure:** producer waits when buffer is full.
- **Reject/drop:** reject or discard data by policy.
- **Durable buffering:** write to storage/broker to absorb bursts.
- **Rate limiting:** cap emission rate.

No single strategy fits all data. For financial events, dropping may be unacceptable; for telemetry, sampling/dropping per policy may be fine.

### 8.1. Backpressure does not fix service time

Backpressure controls how much work enters the system. It can curb queue wait or cap in-flight work, but it does not make actor logic execute in the same duration for every token.

### 8.2. Bounded queues and latency

A large queue helps absorb short bursts yet makes tokens wait longer. A smaller queue surfaces overload earlier via backpressure/rejection, helping bound latency and memory.

### 8.3. Admission control

Before accepting a new firing, the runtime can check buffer capacity, available worker/concurrency slots, downstream demand, and remaining deadline. Admission control helps reject or defer work before backlog grows unboundedly.

## 9. Fixed-Rate Input and Real-Time Execution

A source emitting exactly 100 tokens/s does not mean every token finishes in 10 ms. It only describes the average interval or token emission schedule.

For real-time systems, you also need per-firing/flow deadlines, worst-case execution time (WCET), release times and periods, scheduling policies, blocking times, communication delays, resource contention, and safety margins.

### 9.1. Periodic tasks

If an actor is triggered every 10 ms, its period is 10 ms. That does not mean its execution time is 10 ms. The actor may take 2 ms leaving 8 ms of slack, or take 12 ms and miss its deadline.

### 9.2. WCET and average execution time

Average execution time supports average capacity planning. Real-time schedulability typically requires WCET or a safe bound suited to the model and environment.

Do not substitute mean or p95 for WCET when hard real-time guarantees are required. For soft real-time systems, percentiles and deadline-miss ratios help, yet tail behavior still matters.

### 9.3. Token period and execution deadline

A source emitting a token every 5 ms while an actor takes 7 ms on one sequential worker cannot keep up long-term. You must increase capacity, reduce work, safely parallelize, or apply admission/backpressure. Increasing buffers only delays when backlog surfaces.

## 10. How to Measure Without Misleading Inferences

Measure these metrics independently:

| Metric | Question |
| --- | --- |
| Input token rate | How many tokens per second does the source/edge emit? |
| Output token rate | How many tokens per second does the node emit? |
| Firing rate | How many firings per second does the actor complete? |
| Queue wait | How long does a firing wait before a worker starts? |
| Service time | How long does a worker execute a firing? |
| End-to-end latency | How long does an event take from source to sink? |
| Queue depth | How many tokens/firings are waiting? |
| In-flight | How many firings are accepted but not yet complete? |
| Deadline misses | How many firings finish past their deadline? |

### 10.1. Use a monotonic clock

In Java, use `System.nanoTime()` to measure duration:

```java
long startedAt = System.nanoTime();
process(input);
long elapsed = System.nanoTime() - startedAt;
```

Do not use wall-clock time for short durations because system clocks can be adjusted. Do not compare `nanoTime()` across two processes or two machines.

### 10.2. Measure async stages until completion

If an actor returns a `CompletionStage`, do not stop the timer as soon as the method returns the future:

```java
long startedAt = System.nanoTime();
CompletionStage<Result> stage = processAsync(input);

stage.whenComplete((value, error) -> {
    long elapsed = System.nanoTime() - startedAt;
    recordServiceDuration(elapsed, error);
});
```

This measures logical stage duration, which can include I/O wait. If you need worker occupancy, measure separately how long the callback itself runs until the future is returned.

### 10.3. Histograms instead of averages alone

Track p50/p95/p99 and max service time. Averages can mask very slow firings. Tag metrics by graph/node and outcome; do not use token IDs or payloads as high-cardinality labels.

## 11. Java 17 Example: Fixed Tokens per Firing, Variable Service Time

The example below defines an actor with the contract:

- Each firing consumes exactly 2 tokens.
- Each firing produces exactly 3 tokens.
- CPU workload depends on the `workUnits` field in each token.
- Queue wait and service time are measured separately.
- Three firings with differing input work are dispatched through an executor.

Thus, tokens per firing are fixed while execution time varies.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

public class FixedRateVariableTimeDemo {
    record Token(int value, int workUnits) {}

    static final class Metrics {
        private final LongAdder firings = new LongAdder();
        private final LongAdder inputTokens = new LongAdder();
        private final LongAdder outputTokens = new LongAdder();
        private final LongAdder queueWaitNanos = new LongAdder();
        private final LongAdder serviceNanos = new LongAdder();
        private final AtomicLong maxServiceNanos = new AtomicLong();

        void onStart(long queueWait) {
            queueWaitNanos.add(queueWait);
        }

        void onComplete(
                int consumed,
                int produced,
                long serviceTime) {
            firings.increment();
            inputTokens.add(consumed);
            outputTokens.add(produced);
            serviceNanos.add(serviceTime);
            maxServiceNanos.accumulateAndGet(serviceTime, Math::max);
        }

        void print(long wallElapsedNanos) {
            long count = firings.sum();
            double averageServiceMs = count == 0
                    ? 0.0
                    : serviceNanos.sum() / 1_000_000.0 / count;
            double averageQueueMs = count == 0
                    ? 0.0
                    : queueWaitNanos.sum() / 1_000_000.0 / count;
            double outputRate = wallElapsedNanos == 0
                    ? 0.0
                    : outputTokens.sum() * 1_000_000_000.0
                            / wallElapsedNanos;

            System.out.printf(
                    "firings=%d inputTokens=%d outputTokens=%d "
                            + "avgQueueMs=%.3f avgServiceMs=%.3f "
                            + "maxServiceMs=%.3f outputTokensPerSecond=%.1f%n",
                    count,
                    inputTokens.sum(),
                    outputTokens.sum(),
                    averageQueueMs,
                    averageServiceMs,
                    maxServiceNanos.get() / 1_000_000.0,
                    outputRate);
        }
    }

    static final class Actor {
        private final int consumePerFiring;
        private final int producePerFiring;
        private final ThreadPoolExecutor executor;
        private final Metrics metrics;

        Actor(
                int consumePerFiring,
                int producePerFiring,
                ThreadPoolExecutor executor,
                Metrics metrics) {
            if (consumePerFiring <= 0 || producePerFiring < 0) {
                throw new IllegalArgumentException("Invalid token rates");
            }
            this.consumePerFiring = consumePerFiring;
            this.producePerFiring = producePerFiring;
            this.executor = Objects.requireNonNull(executor);
            this.metrics = Objects.requireNonNull(metrics);
        }

        CompletionStage<List<Token>> fire(List<Token> input) {
            if (input.size() != consumePerFiring) {
                return CompletableFuture.failedFuture(
                        new IllegalArgumentException(
                                "Expected " + consumePerFiring
                                        + " input tokens, got " + input.size()));
            }

            List<Token> immutableInput = List.copyOf(input);
            long enqueuedAt = System.nanoTime();

            return CompletableFuture.supplyAsync(() -> {
                long startedAt = System.nanoTime();
                metrics.onStart(startedAt - enqueuedAt);

                long checksum = 0;
                int totalWork = 0;
                for (Token token : immutableInput) {
                    totalWork = Math.addExact(totalWork, token.workUnits());
                    int iterations = Math.max(1, token.workUnits()) * 20_000;
                    for (int i = 0; i < iterations; i++) {
                        checksum = checksum * 31 + token.value() + i;
                    }
                }

                List<Token> output = new ArrayList<>(producePerFiring);
                for (int i = 0; i < producePerFiring; i++) {
                    output.add(new Token(
                            (int) (checksum + i),
                            Math.max(1, totalWork / Math.max(1, producePerFiring))));
                }

                long completedAt = System.nanoTime();
                metrics.onComplete(
                        immutableInput.size(),
                        output.size(),
                        completedAt - startedAt);
                return List.copyOf(output);
            }, executor);
        }
    }

    static ThreadPoolExecutor newExecutor() {
        return new ThreadPoolExecutor(
                2,
                2,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(8),
                new ThreadPoolExecutor.AbortPolicy());
    }

    static void shutdown(ThreadPoolExecutor executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ThreadPoolExecutor executor = newExecutor();
        Metrics metrics = new Metrics();
        Actor actor = new Actor(2, 3, executor, metrics);

        List<List<Token>> inputs = List.of(
                List.of(new Token(1, 1), new Token(2, 1)),
                List.of(new Token(3, 4), new Token(4, 5)),
                List.of(new Token(5, 12), new Token(6, 18))
        );

        long wallStartedAt = System.nanoTime();
        try {
            List<CompletableFuture<List<Token>>> firings = new ArrayList<>();
            for (List<Token> input : inputs) {
                firings.add(actor.fire(input).toCompletableFuture());
            }

            CompletableFuture.allOf(
                    firings.toArray(CompletableFuture<?>[]::new)).join();
            long wallElapsed = System.nanoTime() - wallStartedAt;

            for (int i = 0; i < firings.size(); i++) {
                System.out.println(
                        "firing-" + (i + 1)
                                + " outputCount=" + firings.get(i).join().size());
            }
            metrics.print(wallElapsed);
        } finally {
            shutdown(executor);
        }
    }
}
```

Save as `FixedRateVariableTimeDemo.java`, compile, and run with JDK 17+:

```text
javac FixedRateVariableTimeDemo.java
java FixedRateVariableTimeDemo
```

Output lines will look like:

```text
firing-1 outputCount=3
firing-2 outputCount=3
firing-3 outputCount=3
firings=3 inputTokens=6 outputTokens=9 avgQueueMs=... avgServiceMs=... maxServiceMs=... outputTokensPerSecond=...
```

Timings depend on the JVM, CPU, and scheduler; do not assert them against fixed constants. What matters is observing that every firing consumes 2 and produces 3 tokens, while service time varies with `workUnits`.

### 11.1. Analyzing the example

- `consumePerFiring` and `producePerFiring` define fixed token counts for every firing.
- `fire` rejects inputs whose token count violates the contract.
- `enqueuedAt` and `startedAt` measure queue wait.
- `startedAt` and `completedAt` measure service time.
- `workUnits` varies the CPU work across firings.
- `outputTokensPerSecond` is calculated from total output and batch wall-clock elapsed time.
- Total service time can exceed wall-clock elapsed time when two workers run in parallel.
- The executor uses a bounded queue; under overload, submissions can be rejected instead of growing the queue unboundedly.

The demo records average and max for readability. Production should record durations into histograms to track p50/p95/p99, along with counting rejected firings and queue depth.

## 12. Common Design Mistakes

| Confusion | Consequence | Remedy |
| --- | --- | --- |
| Fixed tokens/firing means fixed firing time | Misestimated deadlines and capacity | Measure service time separately |
| Fixed average throughput means fixed latency | Ignores queue wait and tail latency | Track p95/p99 and queue depth |
| Static schedule guarantees actors run at exact times | Ignores scheduler/worker contention | Analyze execution time and resource assignment |
| Large buffers solve overload | Backlog and latency grow silently | Bounded buffers and backpressure |
| Adding workers always scales throughput linearly | Increases contention and dependency load | Benchmark across concurrency levels |
| Using average as WCET | Missed deadlines in real-time systems | Determine appropriate WCET/bounds |
| Timing async methods until returning future | Underestimates logical stage duration | Measure until future completion |
| Summing durations of parallel nodes | Miscalculates end-to-end latency | Use per-event traces/timelines |

## 13. Checklist When Reading Token Rate Specifications

When a document or dashboard says "fixed rate", ask:

1. Does the rate refer to tokens/firing or tokens/second?
2. Is this a production rate or a consumption rate?
3. Are token counts fixed across every firing?
4. Is throughput measured at an edge, a node, or the whole graph?
5. Is execution time reported as mean, percentile, max, or WCET?
6. Does it include queue wait and I/O wait?
7. Does the actor run sequentially or with multiple concurrent firings?
8. Are buffers bounded?
9. How are backpressure/rejections handled?
10. Does the scheduler use a static or dynamic schedule?
11. Are there deadlines/periods or only throughput targets?
12. Were numbers measured under realistic load or ideal benchmarks?

## 14. Summary

The number of tokens an actor consumes or produces per firing is a property of the dataflow contract. Token throughput describes how many tokens move per unit time. Execution time describes how long an actor takes to execute one firing; latency also includes queue wait and other delays along the data path.

In SDF, production/consumption rates let you compute repetition vectors, balance tokens, and construct static schedules. They do not by themselves supply execution times. Predicting throughput or deadlines also requires service-time distributions or WCET, worker capacity, communication delays, scheduler behavior, and queueing dynamics.

Do not infer execution time from token rates. Measure firing rate, service time, queue wait, end-to-end latency, buffer occupancy, and deadline misses separately. When arrivals exceed capacity, use bounded queues, admission control, and backpressure to protect the graph.
