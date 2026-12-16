# Balancing Work Granularity with Coordination Overhead

In dataflow, a transformation can be split into many small tasks to run in parallel. However, creating tasks, enqueuing them, scheduling, context switching, passing metadata, synchronization, and collecting results all incur overhead. If tasks are too small, the runtime spends more time coordinating than processing data. If tasks are too large, there are not enough parallel tasks, workers sit idle, and one slow task can delay the entire pipeline.

**Work granularity** is the amount of work grouped into a single scheduling unit: a record, a batch, a partition, a window, or a data slice. Good design balances fixed per-task cost against load-balancing ability, latency, memory, and cancellation/retry granularity.

This lesson belongs to the **Performance** chapter of the `DATAFLOW_PROGRAMMING` module. We will build a cost model, choose batch/chunk sizes, distinguish CPU-bound from I/O-bound work, handle skew and backpressure, and then apply these concepts using Java executors, `ForkJoinPool`, and `CompletableFuture`.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the trade-offs between fine-grained and coarse-grained tasks in dataflow.
2. Estimate scheduling/coordination overhead and per-task cost ratios.
3. Choose batch/chunk sizes based on compute cost, worker count, skew, and latency budgets.
4. Distinguish batching for overhead reduction from parallelism for capacity scaling.
5. Use work stealing and bounded executors suited to the workload type.
6. Identify oversubscription, nested parallelism, false sharing, and head-of-line blocking.
7. Tune granularity based on throughput, tail latency, queue depth, and memory.
8. Benchmark granularity levels using reliable measurements.

## 1. What Is Work Granularity?

A graph can partition inputs into different processing units:

```mermaid
flowchart LR
    S["Input stream"] --> P["Partition / batch"]
    P --> T1["Task 1"]
    P --> T2["Task 2"]
    P --> T3["Task 3"]
    T1 --> M["Merge results"]
    T2 --> M
    T3 --> M
    M --> K["Sink"]
```

Granularity describes task size, not worker count. An 8-worker pool can still execute millions of tiny tasks or a few huge tasks. Two configurations with the same worker count but different granularities can exhibit very different throughput and latency.

### Common Granularity Levels

| Level | Task Unit | Example |
| --- | --- | --- |
| Per-record | One record | Validate a single event, compute one row. |
| Micro-batch | A small group of records | Process 100–1,000 events per task. |
| Batch | A large group of records | Write 10,000 rows in one transaction/bulk request. |
| Partition | One data partition | One worker handles a Kafka partition or key range. |
| Window | One event-time interval | Aggregate all events in a 1-minute window. |
| Stage/task bundle | A fused chain of operators | Deserialize → validate → transform in a single task. |

There is no universal optimal granularity. A single record may be cheap when incrementing a counter yet very expensive when calling a remote API; the same batch size may suit a CPU transform yet be too large for a database write.

### Granularity Differs from Parallelism and Concurrency

- **Granularity:** how much work each task performs.
- **Parallelism:** how many tasks can execute simultaneously.
- **Concurrency:** how many operations exist/are in-flight, including operations waiting on I/O.
- **Batch size:** how many records are grouped into one processing or I/O call; often related to granularity, though not necessarily identical to the task scheduling unit.

You can increase concurrency without increasing CPU parallelism, such as having many HTTP requests awaiting responses. You can also reduce task count via batching while keeping multiple batches running in parallel.

## 2. Two Extremes: Too Fine and Too Coarse

### Too-Fine Tasks

One task per record creates many scheduling units. This helps when per-record processing times vary drastically, but overhead can overwhelm useful computation:

- Frequent future submissions/polls/completions.
- Increased allocation of queue nodes, task objects, callbacks, and metadata.
- More synchronization/atomic operations and context switching.
- Per-task tracing/logging/metrics overhead can become significant.
- Extra cost for merging results and managing cancellation/retries.

### Too-Coarse Tasks

Grouping too many records into one task reduces the number of distributable tasks:

- Fewer tasks than workers leaves CPU cores underutilized.
- The longest task dictates completion time of the entire batch (straggler).
- One task holds more data, raising memory footprint and GC pressure.
- Cancellation/retry must wait for or repeat a large batch.
- First-record latency climbs while waiting for a full batch.

### Visualizing the Trade-Off

```mermaid
flowchart TB
    A["Too-fine tasks"] --> B["Many tasks / high scheduling overhead"]
    B --> C["CPU spent on coordination"]
    D["Too-coarse tasks"] --> E["Few tasks / poor load balance"]
    E --> F["Idle workers, stragglers drag out completion"]
    G["Appropriate granularity"] --> H["Enough tasks to distribute"]
    H --> I["Small overhead relative to computation"]
```

## 3. A Simple Cost Model

Suppose there are `N` records, each costing an average of `c` units of compute time. Each task has fixed coordination overhead `h` (submission, scheduling, bookkeeping, completion). If `g` records are grouped into one task, the number of tasks is:

\[
M = \left\lceil \frac{N}{g} \right\rceil
\]

Total useful work is roughly `N × c`; total scheduling overhead is:

\[
H = M \times h \approx \frac{N}{g}h
\]

Overhead ratio per batch relative to compute:

\[
r = \frac{h}{g c + h}
\]

As `g` grows, the overhead ratio drops. However, task count `M` also shrinks, so if `M` becomes too small to keep workers busy and balanced, parallel efficiency drops.

### Choosing g from an Overhead Budget

If overhead must not exceed fraction `ε` of total per-task time, from:

\[
\frac{h}{g c + h} \leq \varepsilon
\]

we get:

\[
g \geq \frac{h(1-\varepsilon)}{\varepsilon c}
\]

This is only a starting point. `h` and `c` must be measured on the real runtime and workload; caching, allocation, serialization, contention, and task scheduling are not always fixed costs. The formula also omits skew, queue wait, memory, and latency budgets.

## 4. Having Enough Tasks to Saturate Workers and Balance Load

Suppose there are `P` workers and `M` independent tasks. If `M < P`, at least `P - M` workers have no task to run. If `M = P`, each worker receives only one task; one slow task becomes a straggler with no other tasks left for idle workers to pick up.

In practice, more tasks than workers are created so the scheduler can redistribute work when task durations vary. A starting heuristic is a few tasks per worker (e.g., 2–8), followed by benchmarking. This is not a hard rule: uniform workloads may need fewer tasks; heavily skewed workloads or variable task durations may need more smaller tasks.

### Lower Bound on Execution Time

Given total useful computation `W = N × c`, `P` workers, and overhead `H`, ideal execution time cannot be less than:

\[
T_P \geq \max\left(\frac{W}{P},\; T_{critical}\right)
\]

`T_critical` is the duration of the longest dependency path. With independent task chunks of approximate size `g`, a straggler can push makespan toward `g × c` plus overhead. Thus splitting tasks small enough lets the scheduler keep idle workers busy and limits a slow chunk's impact, whereas splitting too small inflates `H`.

A rough estimate for parallel execution time is:

\[
T_P \approx \max\left(\frac{N c + M h}{P},\; T_{critical}\right) + T_{imbalance}
\]

`T_imbalance` represents excess time due to uneven task durations, worker idle gaps, and imperfect scheduling. This formula is only for reasoning about trends; in real runtimes, overhead can overlap with computation and does not always scale linearly.

### Amdahl's Law and Sequential Fractions

Even with good granularity, sequential portions of the graph cap speedup. If the sequential fraction is `s`, maximum speedup across `P` workers by Amdahl's Law is:

\[
Speedup(P) \leq \frac{1}{s + \frac{1-s}{P}}
\]

If a merge stage, global lock, or sink commit runs strictly sequentially, adding upstream tasks cannot exceed that bound. Measure individual stages and the critical path before increasing parallelism.

## 5. Batching: Reducing Overhead While Preserving Distributability

Batching groups multiple records into one processing or I/O call to share fixed costs such as network round trips, transaction setup, serialization headers, and scheduler submissions.

### Benefits

- Fewer tasks/futures for the same number of records.
- Amortizes connection, protocol, transaction, and syscall costs.
- Improves vectorization/compression efficiency and bulk API effectiveness.
- Reduces synchronization or commit frequency.

### Costs

- Must wait for a full batch or flush interval, increasing first-record latency.
- Large batches retain more payloads in memory and can increase GC.
- One error can fail an entire batch; partial failure and retry granularity must be defined.
- Large batches can create stragglers and hurt load balancing.

### Batch Size and Flush Interval

A batch typically flushes when either condition is met:

```mermaid
flowchart TD
    A["Record arrives"] --> B["Add to batch"]
    B --> C{"Batch size reached?"}
    C -->|"Yes"| F["Flush batch"]
    C -->|"No"| D{"Flush timer expired?"}
    D -->|"Yes"| F
    D -->|"No"| B
    F --> G["Submit / write / process"]
```

Configure both `maxBatchSize` and `maxWaitTime`. Size protects throughput; time protects latency during low traffic. For bursty traffic, also enforce byte limits because 1,000 tiny records differ vastly from 1,000 large payloads.

### Example: Estimating Amortization

Suppose a database write has 4 ms fixed overhead and 0.05 ms per-record work. Writing per record costs about 4.05 ms/record. A 100-record batch has total cost near `4 + 100 × 0.05 = 9 ms`, or 0.09 ms/record, assuming the driver and database genuinely support efficient bulk writes.

These numbers are illustrative; large batches can increase lock duration, transaction log pressure, packet sizes, and tail latency. Measure against the real database and verify request limits.

### Batch Size Does Not Have to Equal Task Granularity

An I/O batch may be assembled from multiple parallel transform tasks; conversely, one task may process multiple small batches. Separating the two concepts enables independent tuning:

- **Compute chunk size:** records a CPU task processes before returning results.
- **I/O batch size:** records sent in one request/transaction.
- **Flush interval:** maximum time a record waits in a buffer before dispatch.

## 6. Choosing Granularity by Workload Type

### CPU-Bound

CPU-bound tasks primarily perform computation. The goal is keeping useful cores busy without excessive scheduling overhead or contention.

- Chunks large enough for compute time to vastly outweigh task overhead.
- More chunks than workers to balance varying task durations.
- Avoid unnecessary nested tasks or submitting a future for tiny operations.
- Measure allocations and cache locality; smaller tasks are not automatically faster if data access becomes scattered.
- For pure CPU workloads, start with parallelism near actual CPU quota and measure.

### I/O-Bound

I/O-bound tasks spend most of their time waiting on databases, networks, or files. Increasing in-flight operations can mask latency, though it does not increase downstream capacity indefinitely.

- Size concurrency based on connection pools, rate limits, and dependency capacity.
- Batch requests if the API supports it and semantics permit.
- Set timeouts, cancellation, and retry budgets; large tasks should not hold many requests open indefinitely.
- Use dedicated executors for blocking I/O or non-blocking APIs; do not let blocking tasks occupy workers needed by CPU stages.
- Track queue wait, in-flight count, pool pending counts, and remote latency.

### Mixed Workloads

If a task performs CPU-bound parsing/transformation and blocking I/O together, it can tie up CPU workers while waiting. Splitting the graph into CPU and I/O stages with separate executors/capacities enables independent tuning, though queue handoff and serialization costs between stages must be factored in.

| Workload | Typical Starting Granularity | Key Constraints |
| --- | --- | --- |
| Uniform CPU transforms | Medium/large chunks, more chunks than workers | CPU quota, cache locality, task overhead. |
| Skewed CPU transforms | Smaller chunks with work stealing | Stragglers, partition/key skew. |
| Database bulk writes | Moderate I/O batches | Transaction size, pools, locks, max packet size. |
| HTTP fan-out | Bounded-concurrency requests/batches | Rate limits, timeouts, downstream capacity. |
| Per-key stateful events | Tasks/partitions by key or shard | Ordering, state ownership, and hot keys. |
| Window aggregation | Tasks by key/window/partition | State size, window closing, watermarks. |

## 7. Work Stealing and Schedulers

A simple scheduler places all tasks in a single global queue. When many workers push/poll that queue concurrently, queue contention can become a bottleneck. Work stealing reduces contention by letting workers pull tasks from their own local deques; idle workers can steal tasks from busy workers.

Java's `ForkJoinPool` uses a work-stealing scheduler and suits tasks that decompose recursively into CPU-bound subtasks.

`parallelStream()` also uses parallel execution and by default relies on the common `ForkJoinPool`. Avoid calling blocking I/O inside parallel streams or nesting multiple layers of parallelism uncontrolled; they can compete with other tasks in the JVM for workers. When dedicated executors/capacities are needed, use APIs that accept explicit executors or build pipelines with clear ownership.

```mermaid
flowchart LR
    subgraph W1["Worker 1"]
      Q1["Local deque: A, B, C"]
    end
    subgraph W2["Worker 2"]
      Q2["Local deque: D"]
    end
    subgraph W3["Worker 3"]
      Q3["Local deque: empty"]
    end
    Q3 -. "steal task" .-> Q1
```

### When Work Stealing Helps

- Tasks can be split independently.
- Task processing durations are uneven.
- There are more small tasks than workers for redistribution.
- Stealing cost is lower than workers sitting idle waiting on a large task.

### When Work Stealing Does Not Fix the Problem

- One huge unsplittable task: no worker can steal part of its interior work.
- Tasks block long on I/O or locks; the pool can run out of useful workers.
- All tasks contend on a single lock, hot key, or remote service; redistribution adds no capacity.
- Tasks are too tiny, inflating queue/steal overhead.

### Blocking Inside ForkJoinPool

`ForkJoinPool` is tuned for short, splittable fork/join tasks. Arbitrary blocking I/O on its workers reduces effective parallelism. If blocking is unavoidable, offload to a dedicated I/O executor or use `ForkJoinPool.ManagedBlocker` where appropriate; do not assume the pool automatically compensates for every type of blocking.

## 8. Partitioning, Skew, and Stragglers

Granularity only works if work is distributed fairly evenly. One hot partition/key can hold most of the data; many tiny tasks in empty partitions cannot make up for one hot task.

### Signs of Skew

- Some partitions accumulate lag while others remain nearly empty.
- Large imbalance in worker utilization.
- Low P50 task duration alongside very high p99.
- One key/tenant accounts for most state or requests.
- The final stage waits on one straggler task before merging/emitting.

### Mitigating Skew

- Split large partitions into subranges or sub-shards when semantics allow.
- Use two-stage aggregation: local combine followed by global merge.
- Isolate hot keys and handle them with a dedicated strategy.
- Enforce state/window limits and check key cardinality.
- Give the scheduler multiple independent chunks rather than one task per large partition.

You cannot arbitrarily split a key across shards if per-key ordering or state transitions must be sequential. Where needed, add local aggregation followed by merging under a proven associative/commutative rule.

## 9. Java Example: Splitting CPU Work with ForkJoinPool

The following example sums an integer array. `threshold` controls how many elements a task processes directly before splitting in half. Too small a threshold creates excessive `RecursiveTask` instances; too large a threshold hurts balancing across workers.

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class GranularitySum {
    static final class SumTask extends RecursiveTask<Long> {
        private final long[] values;
        private final int start;
        private final int end;
        private final int threshold;

        SumTask(long[] values, int start, int end, int threshold) {
            this.values = values;
            this.start = start;
            this.end = end;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int length = end - start;
            if (length <= threshold) {
                long sum = 0;
                for (int i = start; i < end; i++) {
                    sum += values[i];
                }
                return sum;
            }

            int middle = start + length / 2;
            SumTask left = new SumTask(values, start, middle, threshold);
            SumTask right = new SumTask(values, middle, end, threshold);
            left.fork();
            long rightResult = right.compute();
            long leftResult = left.join();
            return leftResult + rightResult;
        }
    }

    public static long sum(long[] values, int threshold, int parallelism) {
        if (threshold <= 0) throw new IllegalArgumentException("threshold must be positive");
        ForkJoinPool pool = new ForkJoinPool(parallelism);
        try {
            return pool.invoke(new SumTask(values, 0, values.length, threshold));
        } finally {
            pool.shutdown();
        }
    }
}
```

`left.fork()` pushes one branch to the scheduler; the current worker processes the other branch directly via `compute()` before calling `join()` on the forked branch. This reduces fork count and keeps the worker busy with useful work. With `long` addition, ensure sums do not overflow; the example focuses solely on illustrating granularity.

### Choosing the Threshold

- Threshold too low: task count explodes, raising creation/queue/steal/merge overhead.
- Threshold too high: too few tasks, workers may go idle, and stragglers drag out runtime.
- Well-chosen threshold: each leaf task is long enough to amortize overhead while still providing enough leaf tasks to balance across the pool.

Do not treat the example's threshold as a production default. Choose it by benchmarking with real data sizes, CPU quotas, JVM settings, and workloads.

## 10. Java Example: Batching Records Before Submission

For a stage processing independent records, creating one `CompletableFuture` per record can generate massive task/callback overhead. Records can be chunked so one future is submitted per chunk:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class BatchProcessor {
    record Event(String id, long value) {}
    record Result(String id, long doubled) {}

    static Result transform(Event event) {
        return new Result(event.id(), event.value() * 2);
    }

    static List<Result> process(List<Event> events, int batchSize, Executor executor) {
        if (batchSize <= 0) throw new IllegalArgumentException("batchSize must be positive");

        List<CompletableFuture<List<Result>>> tasks = new ArrayList<>();
        for (int from = 0; from < events.size(); from += batchSize) {
            int start = from;
            int end = Math.min(from + batchSize, events.size());
            List<Event> batch = List.copyOf(events.subList(start, end));

            tasks.add(CompletableFuture.supplyAsync(
                    () -> batch.stream().map(BatchProcessor::transform).toList(),
                    executor));
        }

        return tasks.stream()
                .map(CompletableFuture::join)
                .flatMap(List::stream)
                .toList();
    }
}
```

The example preserves batch order in the future list and flattens results in that order. `List.copyOf` takes a list snapshot so the source cannot mutate batch structure while tasks run; if elements are mutable, use immutable payloads or deep copies per contract.

If one future fails, `join()` throws `CompletionException`; other already-submitted batches may keep running. Production code must define which batches get retried/cancelled, how partial results are collected, and how duplicate side effects at the sink are prevented.

### Bounding In-Flight Batches

The example stores one future per batch; if the input has billions of records, the future list and batches would still grow huge. Production systems should use windowed submission or bounded queues so only a bounded number of batches are in-flight. When the queue is full, producers should block, reduce demand, or reject per backpressure policy; never build an unbounded backlog in heap.

`List.copyOf` rejects null elements. The example assumes non-null events; if the contract allows nulls, validate/route them before batch creation instead of letting `NullPointerException` fire during copying.

## 11. Tuning Granularity for Latency and Memory

Granularity affects not only throughput, but also first-record wait time, tail latency, and memory footprint.

### Latency from Waiting for Batches

If a source emits an average of `λ` records/second and a batch requires `g` records, the first record can wait roughly `(g - 1) / λ` seconds for the batch to fill under uniform arrivals. A flush timer caps maximum wait time, though the batch may be sent partially full.

Under low traffic, large batches raise latency even when throughput is not CPU-bound. Set `maxWaitTime` from the latency budget and measure p95/p99 instead of just averages.

### Memory Footprint

Rough estimate:

\[
Memory_{buffer} \approx B \times S
\]

Where `B` is the number of records held in queues/batches/in-flight and `S` is average payload size. In practice, add object overhead, wrappers, byte buffers, compressed/uncompressed copies, and results awaiting merging.

Increasing batch size and in-flight batch count simultaneously can multiply memory by both factors. Bound batch size (records and bytes), queue capacity, concurrency, and batch retention time.

## 12. Backpressure and Bounded Concurrency

Tuning granularity without bounding in-flight work can degrade performance. If producers generate tasks faster than consumers finish them, queues and future lists grow continuously; the system can run out of memory before throughput improves.

### Bounded Queues

An executor with an unbounded queue often masks overload: `submit` succeeds, yet task wait time climbs, memory accumulates, and p99 latency spikes. Finite queues surface overload early so callers can throttle.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

`CallerRunsPolicy` can provide backpressure by running the task on the submitting thread when the queue is full. This works when producer threads can safely slow down; do not use it carelessly if submissions happen on an event loop or latency-sensitive thread. Rejection policies must match execution context.

Note that `CallerRunsPolicy` does not execute new tasks once the executor has shut down; callers must stop admission and handle lifecycle/rejections explicitly rather than treating this handler as a guarantee that every task will run.

### Granularity and Demand

With Reactive Streams/Flow, demand can be issued in batches. Too small a request causes excessive round trips/protocol callbacks; too large a request forces subscribers to buffer many items and increases memory. A subscriber can request based on free slots in a bounded buffer, then request more once items finish processing.

### Avoid Unbounded Batches

Enforce all limits simultaneously:

- Max records per batch.
- Max bytes per batch.
- Max wait/flush interval.
- Max in-flight batches or records.
- Max concurrent requests to dependencies.
- Retry budget and records held in retry queues.

If any bound is missing, overload may simply shift from one queue to another.

## 13. Granularity for Retries, Cancellation, and Failures

Task size also dictates retry scope and how fast work can be stopped.

### Retry Granularity

- Per-record retry isolates poison records but can increase request overhead.
- Per-batch retry cuts overhead, yet one failing record can trigger re-execution of the entire batch.
- With partial batch commits, track which records already committed so side effects are not repeated.
- Idempotency keys and sink upserts make retries safer.

### Cancellation Granularity

Large tasks take longer to check cancellation; small tasks respond faster at higher overhead. For long CPU loops, check the cancellation flag once per block/chunk rather than on every arithmetic operation.

### Failure Isolation

Large batches widen the blast radius: one serialization or validation error can fail many records. Validate before batch writes, split batches on unknown errors, or route poison records to a DLQ. Do not retry an entire batch endlessly on permanent errors.

### Ordering

If per-key ordering must be preserved, process sequentially within each key/partition while running many keys/partitions in parallel. Granularity must respect state ownership and ordering contracts; splitting one partition without sequencing can scramble order.

## 14. Benchmarking and Measurement

Do not choose batch sizes by guesswork or a single `System.nanoTime()` run. The JVM involves JIT compilation, warm-up, GC, CPU frequency scaling, and background noise; benchmarks require repeated runs under identical workloads.

### Benchmark Matrix

Compare at least:

| Variant | Purpose |
| --- | --- |
| Sequential loop | Baseline with zero scheduling overhead. |
| Task per record | Measure overhead of ultra-fine granularity. |
| Chunked tasks | Measure trade-offs across multiple chunk sizes. |
| Batch I/O | Measure amortization of network/transactions. |
| Different parallelism | Find worker count matching CPU quota/dependency capacity. |

Sweep chunk/batch sizes exponentially (e.g., 1, 16, 64, 256, 1,024, 4,096) and refine around the sweet spot. Test ranges must fit record counts, compute costs, and memory budgets.

### Metrics to Measure

- Throughput: records/second or batches/second.
- Latency p50/p95/p99 and batch fill wait.
- CPU utilization, CPU throttling, and context switches.
- Allocation rate, heap occupancy, GC pauses.
- Executor queue depth, task wait time, and task run time.
- In-flight requests, connection pool pending counts, and downstream latency.
- Error/retry/drop rates and recovery time.

### JMH for Microbenchmarks

Use JMH to measure small compute sections rather than writing ad-hoc benchmark loops lacking warm-up/forks. For end-to-end graphs, system-level load tests are required because queues, connectors, networks, and sinks can dominate results. Use JFR/profilers to pinpoint CPU hot paths and allocations instead of looking only at throughput.

### Benchmarks Must Preserve Identical Semantics

When comparing granularities, verify every variant:

- Processes the same inputs and produces the same logical outputs.
- Preserves identical delivery/retry guarantees.
- Does not skip commits/flushes in one variant.
- Uses the same concurrency limits and resource budgets.
- Accounts for submission, queue wait, merge, and sink commit times if they fall under the SLA.

If one variant looks "faster" by skipping validation, durability, or result collection, the comparison is invalid.

## 15. Fusion and Scheduling Boundaries

In a graph, each operator can run as a separate task, or consecutive operators can be fused into a single task. Fusion reduces queue handoffs, object allocations, and scheduling overhead; splitting stages improves observability, independent scaling, and workload isolation.

### When Fusion Helps

- Operators are lightweight, stateless, and share the same workload type.
- No buffer or async boundary is needed between the operators.
- Data passes directly via function calls without serialization/deserialization.
- Stage handoffs represent a major share of the profile.

### When to Keep Boundaries

- Two stages have different workload profiles (CPU-bound vs. blocking I/O).
- Separate buffering, backpressure, or retries are needed between stages.
- Independent scaling, partitioning, or failure-domain isolation is required.
- One stage has high latency and needs separate metrics/traces.

Over-fusing creates long tasks and limits rescheduling; over-splitting inflates handoff overhead. Tune boundaries based on profiles and operational needs, not simply to reduce node counts on a diagram.

### Data Locality

Contiguous chunks in arrays or partitions typically exploit cache locality better than random access. However, multiple workers writing to adjacent variables can cause false sharing on cache lines even when the variables are logically independent. Use profilers/performance counters when suspected; do not pad data blindly before measuring.

## 16. Common Tuning Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Creating a task per tiny operation | Scheduling/queue/callback overhead exceeds compute | Chunk into batches or fuse lightweight operators. |
| Grouping all input into one task | Low parallelism, high memory, long stragglers | Split into chunks with enough tasks to balance workers. |
| Choosing batches solely for throughput | First-record latency and p99 climb | Combine max size with flush intervals and latency budgets. |
| Unbounded queues | Backlog/heap grows until OOM | Bounded queues, admission control, and backpressure. |
| Adding workers when downstream is saturated | More contention and in-flight requests, worse downstream overload | Cap concurrency to dependency capacity. |
| Using the common pool for blocking I/O | CPU tasks suffer starvation | Dedicated executor or non-blocking APIs. |
| Nested parallelism | Oversubscription, context switching, and contention | Choose one layer to own parallelism or enforce a total budget. |
| Benchmarking only one chunk size | Easy to overtune to one workload/sample | Sweep multiple sizes and test across data distributions. |
| Ignoring skew | One hot partition dictates tail latency | Split/shard where semantics permit; local combine then merge. |
| Retrying entire batch on one bad record | Wasted work and potential duplicate side effects | Partial failure handling, idempotency, and smaller retries. |
| Fusing CPU and I/O stages | Blocking I/O ties up CPU workers | Keep boundaries or separate executors by workload. |
| Measuring only averages | Hides stragglers and tail latency | Track p95/p99, queue age, and per-partition metrics. |

## 17. Granularity Selection Workflow

1. **Characterize workload:** CPU, I/O, or mixed; record size, compute cost, and processing-time distribution.
2. **Define SLAs:** throughput, p95/p99 latency, cancellation responsiveness, and recovery time.
3. **Measure baseline:** sequential and current setups; separate compute from queue/scheduling/I/O waits.
4. **Estimate overhead:** measure task/future/queue/serialization costs and pick an initial chunk size keeping overhead below budget.
5. **Ensure enough tasks:** provide more independent chunks than workers for balance, without creating unbounded queues.
6. **Bound resources:** batch size, bytes, queue capacity, in-flight limits, and dependency concurrency.
7. **Sweep parameters:** vary chunk size, batch size, flush interval, and parallelism.
8. **Check skew:** inspect record/key/partition distributions and task durations; examine p99/stragglers.
9. **Verify correctness:** ordering, retries, partial failures, idempotency, and output equality.
10. **Roll out carefully:** canary/config rollout, monitor metrics, keep rollback ready.

### Starting Heuristics

- Very cheap CPU tasks: start with chunks larger than one record; measure overhead before splitting finer.
- Highly variable CPU tasks: create more smaller chunks and use a work-stealing scheduler.
- Bulk I/O APIs: step up batch size while capping bytes and flush wait.
- Latency-sensitive streams: use short flush timers and cap batch fill delay.
- Quota-limited dependencies: keep concurrency within confirmed capacity/rate limits.
- Stateful per-key work: preserve sequential order per key; parallelize across keys/partitions.

These heuristics are starting points only; benchmarks and production telemetry determine the final settings.

## 18. Self-Check Exercises

**Question 1.** What does work granularity describe?

**Answer:** The amount of work grouped into a single scheduling unit, such as a record, batch, partition, or chunk.

**Question 2.** Why can overly small tasks reduce throughput?

**Answer:** Scheduling, queueing, callback, allocation, synchronization, and merge overheads grow relative to useful computation.

**Question 3.** Why do overly large tasks hurt load balancing?

**Answer:** There may be fewer tasks than workers; idle workers cannot steal work from an unsplittable large task, and stragglers dictate makespan.

**Question 4.** If task overhead is 2 ms and per-record compute is 0.1 ms, roughly how many records minimum are needed per batch to keep overhead below 10% under the simple model?

**Answer:** `g >= 2 × (1 - 0.1) / (0.1 × 0.1) = 180` records. This is an ideal estimate; adjust with benchmarks.

**Question 5.** Do batch size and task granularity have to be identical?

**Answer:** No. One task can process multiple batches, or multiple CPU tasks can feed data into one I/O batch.

**Question 6.** Why can large batches raise latency even when throughput improves?

**Answer:** The first record must wait for the batch to fill or the flush timer to fire; large batches can also raise queue wait and tail latency.

**Question 7.** In what scenario is work stealing most effective?

**Answer:** Many independent, splittable tasks with variable processing times; idle workers steal tasks from busy workers.

**Question 8.** Why shouldn't concurrency be increased indefinitely for I/O-bound workloads?

**Answer:** Connection pools, rate limits, and downstream capacity are finite; too many requests cause queueing, timeouts, and overload.

**Question 9.** One partition holds 80% of the data while other partitions are nearly empty. Will adding workers completely fix it?

**Answer:** No, if the hot partition remains a single unsplittable task. Skew must be addressed via sub-partitioning, hot-key strategies, or local combines if semantics allow.

**Question 10.** Which conditions must stay constant when benchmarking granularity?

**Answer:** Identical input/output semantics, delivery/retry guarantees, concurrency/resource budgets, and accounting for all submission, queue wait, merge, and commit work within the SLA.

## Key Takeaways

- **Granularity** is the amount of work per task; small tasks improve load balancing at higher scheduling overhead, while large tasks amortize overhead at the cost of reduced parallelism and worse stragglers/memory.
- Estimate overhead as per-task cost relative to useful compute; formulas are starting points, not substitutes for benchmarks.
- Generate enough chunks to keep workers busy and balanced; no single tasks-per-worker heuristic fits all workloads.
- Batching amortizes fixed I/O costs, but requires size, byte, flush-time, and partial-failure bounds.
- CPU-bound and I/O-bound work require separate executor/concurrency policies; do not let blocking I/O occupy CPU workers.
- Work stealing helps independent tasks with uneven durations; it cannot fix giant unsplittable tasks, hot locks, or downstream saturation.
- Bounded queues/backpressure protect memory; bound batching, in-flight work, and retries at every boundary.
- Tune granularity against throughput, p95/p99 latency, queue age, allocations/GC, skew, and correctness.
- Benchmarks must preserve identical semantics and measure scheduling, queueing, merging, I/O, and commits inside the SLA.

A good configuration is not the one with the smallest tasks or largest batches. It is the one where **coordination overhead is small relative to useful work, while enough independent units remain for the scheduler to balance load and satisfy latency and resource budgets**.