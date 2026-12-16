# Task Granularity and Coordination Overhead

In **dataflow programming**, a graph describes computations and the dependency relations between them. The scheduler decides when an eligible task is dispatched for execution, which worker receives it, and how many tasks run concurrently. One decision with major performance impact is **task granularity**: how much work should each task perform before returning control to the runtime?

If tasks are split too fine, the time spent creating tasks, enqueuing them, waking workers, synchronizing, and collecting results can exceed useful computation time. If tasks are too coarse, there may not be enough independent tasks to utilize multiple workers; one slow task can also stall an entire pipeline branch. Thus, designing granularity is a balancing problem between **coordination overhead, parallelism, load balance, and latency**.

This lesson explains the cost model, how to choose chunk/batch sizes, the effects of skewed data and locality, and demonstrates these ideas with Java `ForkJoinPool`, `RecursiveTask`, and `CompletableFuture`.

## 1. What Is Task Granularity?

**Task granularity** describes the amount of useful work a task performs before finishing or yielding control back to the scheduler. Work can be divided at several levels:

| Granularity Level | Example | Characteristics |
| --- | --- | --- |
| Very fine | One addition, one simple record | Many tasks; overhead easily dominates |
| Per-element | Processing one event or one data row | Easy to distribute, but can create too many tasks |
| Per-chunk/batch | Processing 500 or 10,000 records per task | Reduces coordination frequency; requires picking a suitable size |
| Per-partition | One task processes one data partition | Leverages locality; can become imbalanced if partitions are skewed |
| Per-stage/operator | One task runs an operator chain or large stage | Low overhead; reduces ability to scale individual steps independently |

Example pipeline reading 1 million records and normalizing them:

```mermaid
flowchart TD
    S["1,000,000 records"] --> A["Split work"]
    A --> T1["Task 1: records 0..999"]
    A --> T2["Task 2: records 1000..1999"]
    A --> T3["..."]
    A --> TN["Task N"]
    T1 --> M["Collect results"]
    T2 --> M
    T3 --> M
    TN --> M
```

If each task handles 1 record, the runtime must manage 1 million tasks. If each task handles 1,000 records, only 1,000 tasks exist. However, if each chunk has 100,000 records, there are only 10 tasks; on a 32-worker machine, many workers may have nothing to run.

There is no single chunk size that fits every workload. A task must be large enough that coordination cost is small compared to useful work, yet small enough to expose sufficient independent units and distribute load reasonably.

## 2. Cost Model: Useful Work vs. Overhead

Notation:

- \(g\): useful computation time of one task.
- \(h\): cost of creating, scheduling, handing off, and completing a task (average estimate).
- \(n\): number of tasks.
- \(W\): total useful work of the entire pipeline.
- \(P\): number of workers that can execute concurrently.

With tasks of similar cost, the ideal total time for the computation part is approximately \(W/P\). With \(n\) tasks each incurring average overhead \(h\), total overhead is roughly \(nh\), excluding queue contention, synchronization, and result-combining costs:

\[
T \approx \frac{W}{P} + nh + T_{\text{coordination}}.
\]

This is a simple mental model, not an exact prediction formula for every scheduler. In practice, overhead can overlap across workers; some tasks are lazily created; and resource wait times vary with load.

### 2.1. How Big Is the Overhead Share?

For a single task, the fraction of time not doing useful work is:

\[
\text{overhead ratio}=\frac{h}{g+h}.
\]

Suppose average coordination overhead is \(h=10\,\mu s\):

| Useful work \(g\) | Total time \(g+h\) | Overhead ratio |
| ---: | ---: | ---: |
| 10 \(\mu s\) | 20 \(\mu s\) | 50% |
| 90 \(\mu s\) | 100 \(\mu s\) | 10% |
| 190 \(\mu s\) | 200 \(\mu s\) | 5% |
| 990 \(\mu s\) | 1,000 \(\mu s\) | 1% |

To keep overhead below 5% under this model, \(g\) needs to exceed roughly \(19h\). That number is purely **illustrative**, since \(h\) must be measured in the real environment and also depends on task creation, executor, contention, data size, and runtime.

### 2.2. Why Does Splitting Too Small Slow Things Down?

Suppose there are one million elements, each needing only \(2\,\mu s\) to process, while task creation/coordination costs \(8\,\mu s\). Creating one task per element causes each task to spend 80% of its time on overhead under the simple model. Grouping 500 elements into one task yields about \(1,000\,\mu s\) of useful computation while task coordination cost is incurred only once.

Grouping tasks does not eliminate all overhead: data splitting, queueing, synchronization, and result collection still have costs. Still, it reduces how often the runtime manages tiny work units.

## 3. Why Is Splitting Too Coarse Also Bad?

Overly coarse tasks reduce the number of independent work units. With only 4 tasks on a 16-worker machine, at most 4 workers have work during that stage; the rest sit idle. Furthermore, if three tasks finish quickly while the last task is ten times slower, the entire stage's completion time is dictated by the slow task.

A useful perspective is the **work/span model**:

- \(W\) (work): total amount of work required when summing computation time across all tasks.
- \(S\) (span or critical path): duration of the longest dependency path ignoring worker-count limits.

With \(P\) workers, completion time cannot be less than:

\[
T_P \geq \max\left(\frac{W}{P}, S\right).
\]

This is an ideal lower bound. Actual time also adds scheduling overhead, waiting for data, network transfer, and resource contention.

**Theoretical maximum parallelism** is often expressed as \(W/S\). Creating only a few huge tasks can fail to exploit the inherent parallelism of the problem.

```mermaid
flowchart LR
    subgraph COARSE["Too coarse"]
        A1["Task A"] --- A2["Task B"]
        A2 --- A3["Task C"]
    end
    subgraph FINE["Finer"]
        B1["A1"] --- B2["A2"]
        B2 --- B3["A3"]
        B3 --- B4["A4"]
        B4 --- B5["A5"]
        B5 --- B6["A6"]
    end
```

The diagram illustrates more independent tasks, not that increasing task count is always better. If tasks become too small, the gains of parallelism can be wiped out by overhead.

## 4. Granularity and Load Balancing

In a pipeline, per-element processing time can vary. For example, some files are a few KB while others are several GB; some customers have few events while one hot customer has millions of events.

### 4.1. Fixed Chunks

Splitting data into chunks with the same number of elements:

```text
Chunk 1: 0..999
Chunk 2: 1000..1999
Chunk 3: 2000..2999
...
```

The advantage is simplicity, easy task count calculation, and reduced overhead. The disadvantage is that equal element counts do not guarantee equal processing times. If chunk 3 contains many complex records, the worker handling it may take much longer.

### 4.2. Dynamic Chunks and Work Stealing

For uneven workloads, we can create moderately sized chunks and let workers pick up work when idle. In work stealing, an idle worker can steal tasks from another worker's queue (per runtime policy). This improves load balance, at the cost of extra synchronization and potentially lower locality if tasks move far from their data.

### 4.3. Too-Small vs. Too-Large Tasks

| Characteristic | Too-Small Tasks | Too-Large Tasks |
| --- | --- | --- |
| Scheduler overhead | High | Low |
| Load balancing | More flexible | Hard to smooth out slow tasks |
| Parallelism degree | Many tasks available | May lack enough tasks |
| Task management memory | Can grow sharply | Less task metadata |
| Startup latency | Many dispatches | Fewer dispatches |
| Locality | Easily scattered away from data | Can keep data near the worker |
| Cancellation/retry | Small scope | One failed task may require redoing lots of work |

**Good granularity** depends on the distribution of processing times, not just element counts. When per-record time is highly skewed, dynamic chunks can outperform static chunks; when work is uniform and well partitioned, fixed chunks are usually easier to optimize.

## 5. Choosing Granularity by Workload Type

Do not apply one task size to every type of operator.

| Workload Type | Common Splitting Approach | Reason |
| --- | --- | --- |
| CPU-bound, small repeated calculations | Chunks large enough to reduce dispatch | Exploits cache and lowers overhead |
| CPU-bound, skewed per-item times | Many moderate chunks, dynamic scheduling | Idle workers can pick up remaining work |
| I/O-bound, API/DB calls | Limit concurrent requests; batch if API supports it | Avoids exhausting connections, quotas, and workers |
| Large file reads/writes | Chunk by block or partition | Exploits sequential I/O and locality |
| Event streaming | Batch by size or time, paired with backpressure | Balances throughput and latency |
| Keyed stateful work | Split by key/partition and preserve ownership | Avoids unnecessary state synchronization |
| Tasks with side effects | Granular enough for safe retry, using idempotency | Shrinks rework scope and prevents duplicate effects |

### CPU-Bound

For CPU-bound work, each task should perform enough computation that overhead is small compared to useful work. `ForkJoinPool` can recursively split a data range into smaller subranges until reaching a threshold.

### I/O-Bound

For I/O, tasks may spend most of their time waiting on network or disk. Splitting finer does not necessarily increase throughput if the external service has reached quota. Limit concurrency, timeouts, and connection pools. A task waiting on slow I/O should not occupy worker resources indefinitely.

### Streaming

In streaming, larger batches often improve throughput while increasing wait time to accumulate a full batch and raising memory usage. Small batches lower latency while increasing dispatches and overhead. Flush by **maximum size or maximum time** so a sparse stream does not wait forever to fill a batch.

## 6. Choosing Chunk Size Systematically

A practical process:

1. Measure per-element processing cost and dispatch cost in the target environment.
2. Estimate the desired useful time per task.
3. Pick a chunk large enough that overhead is only a small fraction of the task.
4. Ensure chunk count exceeds worker count sufficiently to allow load balancing.
5. Test with representative data, including skewed distributions and bursts.
6. Measure queue wait, task duration, throughput, latency, and memory.
7. Benchmark multiple sizes; select according to SLA goals rather than picking peak throughput alone.

### An Estimation Example

Suppose there are 2,000,000 records, each taking an average of \(5\,\mu s\) CPU, on a machine with 8 effective workers. Total useful work is roughly:

\[
W = 2,000,000 \times 5\,\mu s = 10\,s.
\]

The work-based lower bound is \(W/P=1.25\,s\), excluding critical path and overhead. Choosing a chunk of 2,000 records creates 1,000 tasks; choosing a chunk of 100,000 records yields only 20 tasks. Both exceed 8 workers, yet the 20-task option leaves less room to balance load if some chunks contain slow records.

If dispatch overhead is \(50\,\mu s\) per task, total nominal overhead is roughly 50 ms and 1 ms, respectively. This is not a real-time prediction; it merely illustrates the trade-off: smaller chunks improve load-balancing opportunities at the expense of more dispatches.

### Do Not Optimize Around a Single Number

| Goal | Metrics to Observe |
| --- | --- |
| High throughput | Records/second, bytes/second |
| Low latency | End-to-end p50, p95, p99 |
| CPU efficiency | CPU utilization, useful work, context switching |
| Stable queues | Queue depth, queue wait, backpressure time |
| Stable memory | Heap, allocation rate, GC pauses, buffer occupancy |
| Load balance | Task duration per worker, idle time, work-steal count |

## 7. Operator Fusion and Coordination Boundaries

In a dataflow graph, each edge or task boundary can incur data transfer, serialization, queueing, and scheduling costs. If two simple operators always run sequentially on the same worker, the runtime can perform **fusion/chaining** to combine them into a single larger task:

```text
Before fusion:
Source -> [Task: Parse] -> queue -> [Task: Filter] -> queue -> [Task: Map]

After fusion:
Source -> [Task: Parse -> Filter -> Map]
```

Fusion reduces dispatches and intermediate data, though it can forfeit the ability to scale operators individually. If `Filter` is tiny while `Map` is heavy, fusing them can make load distribution harder. If `Parse` can stall an entire branch, keeping stages separate aids independent observation and tuning.

### When Should Tasks Be Separated?

- There is a slow I/O step needing its own pool or concurrency limit.
- There is a step requiring partitioning/shuffling or moving data to another worker.
- There is a step that can run independently in parallel and is large enough to amortize overhead.
- Error isolation, retries, or timeouts are needed per step.
- Buffers are needed to absorb bursts and backpressure between stages.

### When Should Operators Be Fused?

- Transformations are small, pure, and always execute together.
- Intermediate data is small while dispatch/serialization overhead is large relative to computation.
- Keeping data near CPU/cache is beneficial.
- Operators do not need separate scaling or monitoring.

## 8. Java Example: Recursive Splitting with ForkJoinPool

The following example sums an integer array. The task splits the data range in half until the range size is less than or equal to a **threshold**, at which point it computes sequentially. The threshold is the granularity decision.

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class GranularityForkJoinDemo {
    static final class SumTask extends RecursiveTask<Long> {
        private static final long serialVersionUID = 1L;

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
            SumTask left = new SumTask(
                    values, start, middle, threshold);
            SumTask right = new SumTask(
                    values, middle, end, threshold);

            left.fork();
            long rightResult = right.compute();
            long leftResult = left.join();
            return leftResult + rightResult;
        }
    }

    public static void main(String[] args) {
        int size = 10_000_000;
        int threshold = 100_000;
        long[] values = new long[size];

        for (int i = 0; i < values.length; i++) {
            values[i] = i % 1_000;
        }

        ForkJoinPool pool = new ForkJoinPool();
        try {
            long result = pool.invoke(
                    new SumTask(values, 0, values.length, threshold));
            System.out.println("elements=" + size);
            System.out.println("threshold=" + threshold);
            System.out.println("sum=" + result);
            System.out.println("parallelism=" + pool.getParallelism());
        } finally {
            pool.shutdown();
        }
    }
}
```

Save as `GranularityForkJoinDemo.java`, compile and run on JDK 17 or later:

```text
javac GranularityForkJoinDemo.java
java GranularityForkJoinDemo
```

Expected sum:

\[
10,000 \times (0+1+\cdots+999)
=10,000\times499,500
=4,995,000,000.
\]

Actual worker count depends on environment configuration; the resulting sum stays constant. With threshold 100,000, the recursion tree has about 128 leaf tasks for a 10-million-element array (when evenly halved). Lowering the threshold increases leaf tasks and coordination cost; raising the threshold reduces task counts but may limit parallelism.

### Experiment with Different Thresholds

Run again with values like 10,000, 50,000, 100,000, 500,000, and 1,000,000. Do not draw conclusions from a single run: timings are also affected by JIT warm-up, GC, machine load, CPU frequency, and other processes. For serious benchmarking, use multiple measurements, warm-up runs, and a proper benchmarking tool such as JMH.

## 9. CompletableFuture Example: Splitting Data into Batches

With a finite executor, one future can be created per chunk rather than per element. The snippet below illustrates the core pattern; `values` and `cpuPool` are initialized by the calling program:

```java
int batchSize = 50_000;
List<CompletableFuture<Long>> partials = new ArrayList<>();

for (int start = 0; start < values.length; start += batchSize) {
    final int from = start;
    final int to = Math.min(start + batchSize, values.length);

    partials.add(CompletableFuture.supplyAsync(() -> {
        long partial = 0;
        for (int i = from; i < to; i++) {
            partial += values[i];
        }
        return partial;
    }, cpuPool));
}

CompletableFuture<Long> total =
        CompletableFuture.allOf(
                partials.toArray(CompletableFuture[]::new))
                .thenApply(ignored -> partials.stream()
                        .mapToLong(CompletableFuture::join)
                        .sum());
```

This is an illustrative snippet requiring imports `java.util.ArrayList`, `java.util.List`, and `java.util.concurrent.CompletableFuture`. `values` is an existing array, and `cpuPool` is an executor created and closed by the application.

If the array has \(N\) elements and batch size is \(B\), the number of created futures is approximately:

\[
\left\lceil\frac{N}{B}\right\rceil.
\]

Large batches reduce future count but can reduce the number of ready tasks and lengthen batch wait time. Small batches improve load-balancing ability but create more futures and callbacks.

**Note on limits:** the snippet above creates all futures immediately inside the loop. That suits finite datasets with a moderate number of chunks; for millions of chunks or unbounded sources, all futures should not be queued in memory at once. Use bounded producers, semaphores, bounded queues, or wave-based processing instead.

## 10. Batch Size and Backpressure in Streaming

In streaming, batches are typically formed from a continuous stream of items. Two thresholds are commonly used:

- **Max batch size:** emit the batch when \(B\) items accumulate.
- **Max wait time:** emit the batch after waiting time \(t\), even if \(B\) items have not arrived yet.

A size-**or**-time flush rule balances throughput and latency. Waiting only for size can trap elements from a sparse source inside a buffer for too long.

In Reactive Streams, demand is expressed via `Subscription.request(n)`. For a batching operator, clarify:

- Is downstream demand measured in **batches** or **elements**?
- How many elements does a batch hold at most?
- How many batches can be pending or actively processing?
- On subscription cancellation, are partial batches discarded, flushed, or saved?
- On error, are items in the batch re-emitted?

**Backpressure does not replace concurrency limits.** Demand caps items delivered under the protocol; concurrency limits control active tasks; bounded buffers control waiting data. A pipeline may need all three.

## 11. Granularity, Locality, and Data Transfer Cost

Small tasks are easy to move to other workers, yet moving a task can drag data or state along with it. If the data is much larger than the computation, transfer cost can outweigh parallel gains.

Example:

- Task A reads partition 0 and computes right on the worker holding the data.
- If the scheduler migrates the task to another worker, data must be sent over the network or re-read from storage.
- If the task performs only a tiny computation over large data, migrating the task is an expensive decision.

This is why distributed schedulers often weigh **data locality**: preferring to run tasks close to their data or state. Too-fine granularity can inflate migrations, serialization, and metadata management. Too-coarse granularity prevents heavy partitions from being shared across multiple workers.

### Data Skew

Suppose 8 partitions have record counts:

```text
P0: 100,000
P1: 100,000
P2: 100,000
P3: 100,000
P4: 100,000
P5: 100,000
P6: 100,000
P7: 1,300,000
```

If one task processes each partition, the worker assigned P7 can lag far behind. Splitting P7 into smaller chunks helps distribute load, though if the partition holds keyed state, splitting must preserve semantics and include a state/result merging step.

## 12. Measuring to Find the Right Granularity

Collect the following:

| Metric | Signals to Look For |
| --- | --- |
| Task duration (p50/p95/p99) | Too-short tasks may suffer overhead; long tails indicate imbalance |
| Scheduler queue wait | Tasks wait long despite short compute times |
| Worker idle time | Too few tasks or unsatisfied dependencies |
| Task count / allocation rate | Too many tiny tasks increase GC and metadata churn |
| Work-steal count | Are there imbalances or skewed local queues? |
| CPU utilization | Low CPU can indicate I/O, locks, queueing, or lack of tasks |
| Backpressure time | Is downstream unable to keep up or are buffers constrained? |
| Data movement / serialization bytes | Are locality and exchange costs too high? |
| End-to-end latency | Do large batches raise wait time to accumulate data? |

Do not measure total runtime just once. Use representative data, warm up the runtime/JIT, repeat runs, and compare p50/p95. If workload patterns shift sharply over time, re-evaluate settings or use adaptive batching if supported by the framework.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One task per tiny operation | Scheduling overhead exceeds useful computation | Fuse operations or increase chunk size |
| One task for the entire dataset | Insufficient parallelism, hard to retry and scale | Split into partitions/chunks |
| Overly large chunks with skewed data | One worker becomes a straggler | Smaller chunks or dynamic scheduling |
| Creating all futures at once | High heap, queue, and callback pressure | Cap in-flight futures |
| Adding workers without measuring | Contention, context switching, or I/O saturation | Measure bottlenecks before scaling |
| Choosing batch size solely for throughput | Latency can violate SLA | Measure both throughput and p95/p99 |
| Splitting stateful operators arbitrarily | Race conditions or wrong per-key order | Define state ownership and key partitioning |
| Ignoring locality | High network/serialization cost | Place tasks near data when possible |

## 14. Practice Exercises

### Exercise 1 — Choosing Chunk Size

A pipeline processes 4 million records, each taking roughly \(20\,\mu s\) of CPU. The machine has 16 workers. You consider chunks of 100, 1,000, 10,000, and 100,000 records.

**Hint:** chunk 100 creates 40,000 tasks; chunk 1,000 creates 4,000; chunk 10,000 creates 400; chunk 100,000 creates only 40. Measure dispatch overhead, per-task time, and data skew. 40 tasks can still parallelize across 16 workers, yet leave less slack for load balancing than 400 tasks.

### Exercise 2 — Skewed Data

One partition holds 70% of the data while the rest are tiny. Will increasing the worker count completely solve this?

**Hint:** No if each partition is assigned to a single task and the hot partition cannot be split. Consider sub-partitions/chunks, key salting, or partial aggregation, while preserving state and ordering semantics.

### Exercise 3 — Streaming Batch

A source emits only 5 events/second, yet the batch size is 1,000. What happens if flushing occurs only when the batch is full?

**Hint:** Batches wait a very long time; latency is high even when buffers are mostly empty. Add a max wait time or flush based on watermarks/windows.

### Exercise 4 — One Future per Element

A list contains 10 million elements. Why is creating 10 million `CompletableFuture` instances at once risky?

**Hint:** Consumes memory for futures/callbacks, can bloat queues, increases GC, and pressures the scheduler. Split into batches, limit in-flight tasks, or use a demand-driven stream.

### Exercise 5 — Uneven Task Durations

Some tasks take 1 ms while others take 5 seconds. What issue can fixed static chunks run into?

**Hint:** A worker receiving a heavy chunk becomes a straggler while other workers go idle. Dynamic scheduling/work stealing with moderately sized tasks can improve balance, provided migration and locality costs are acceptable.

## 15. Granularity Selection Checklist

Before finalizing granularity for an operator, determine:

1. Average useful work and per-element time distribution.
2. Dispatch, queue, callback, and result-combining overhead.
3. Worker count, maximum parallelism, and critical path length.
4. Number of chunks needed so workers do not starve for work.
5. Load skew across partitions, keys, or batches.
6. Buffer capacities, in-flight task count, and heap limits.
7. CPU, I/O, network, and data locality.
8. Latency, throughput, and fairness requirements.
9. Per-task retry, cancellation, and side-effect handling.
10. How to measure and benchmark multiple configurations on representative data.

## 16. Summary

**Task granularity** determines how many work units the scheduler must manage and how much useful computation each unit performs. Tasks that are too small inflate scheduling overhead, allocations, and synchronization; tasks that are too large reduce parallelism, hinder load balancing, and widen retry scope.

Start from the cost model and real workload: measure useful time, overhead, task distribution, critical path, and resource limits; then experiment with different chunk sizes, batch sizes, or thresholds. For CPU-bound work, recursive splitting and work stealing can help; for I/O-bound work, concurrency and connection limits matter more; for streaming, batching must be paired with demand, bounded buffers, and backpressure.

There is no single optimal number for all pipelines. Good granularity is the one that keeps **overhead small enough, workers adequately supplied, load well distributed, and latency within requirements**.
