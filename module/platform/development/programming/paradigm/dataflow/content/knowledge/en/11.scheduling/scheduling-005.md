# Pipeline Stage Parallelism and Data Partition Parallelism

A dataflow pipeline typically consists of multiple sequential stages: reading data, validating, transforming, aggregating, and writing results. There are two common ways to organize parallelism:

- **Pipeline/stage parallelism:** different stages operate concurrently on different items or batches of data. At the same instant, record A may be being written, record B transformed, and record C read.
- **Data/partition parallelism:** the same processing logic is applied concurrently to multiple independent portions of data. For example, four workers normalize transactions simultaneously, each receiving a different partition.

These two approaches address different bottlenecks and are frequently combined. This lesson belongs to the **Scheduling** chapter of the **DATAFLOW_PROGRAMMING** module and focuses on how work is assigned to actors/workers, exploiting dependency relations, controlling queues, backpressure, ordering, and performance. Examples use Java 17, **CompletableFuture**, and Reactive Streams concepts.

## 1. Two Dimensions of Parallelism

Imagine an order processing pipeline with three stages:

1. Read orders from the source.
2. Normalize and validate data.
3. Write results to the target system.

The stages for **a single order** still have dependency relations: reading must finish before validation, and validation before writing. However, when multiple orders exist, they can occupy different stages at the same time:

```mermaid
flowchart LR
    subgraph Read["Read stage"]
        R1["Read order B"]
        R2["Read order C"]
    end
    subgraph Transform["Transform stage"]
        T1["Validate order A"]
    end
    subgraph Write["Write stage"]
        W1["Write earlier order"]
    end
    Read --> Transform --> Write
```

This is **pipeline parallelism**: parallelism across stages. It leverages wait times or specialized resources of individual steps, without removing the dependencies within a single item.

With **data parallelism**, we keep a single processing stage, split data into multiple partitions, and run the same computation across partitions:

```mermaid
flowchart TD
    A["Transaction set"] --> P["Partition"]
    P --> W1["Worker 1<br/>same transform"]
    P --> W2["Worker 2<br/>same transform"]
    P --> W3["Worker 3<br/>same transform"]
    W1 --> M["Merge results"]
    W2 --> M
    W3 --> M
```

Each worker executes identical logic on different data. If partitions are independent and relatively balanced in size, throughput can be increased by adding workers or processors.

### Distinguishing the Unit of Parallelization

| Criterion | Pipeline/Stage Parallelism | Data/Partition Parallelism |
| --- | --- | --- |
| Unit of parallelism | Different stages/operators | Multiple data chunks of the same operator |
| Example | Read, transform, write overlapping | Multiple workers filtering transactions concurrently |
| Primary dependency | Stage ordering within one element | Independence across partitions |
| Resources | Can use separate executors or hardware per stage | Multiple workers performing the same kind of work |
| Primary benefit | Reduces idle time between stages, increases pipeline throughput | Scales a stage's capacity by splitting data |
| Primary risk | A slow stage builds upstream backlog | Skewed partitions, improperly shared state/locks |
| Combination | Pass results to the next stage | Merge local results or keep partitions independent |

**Concurrency and parallelism are not completely identical.** Concurrency means multiple tasks make interleaved progress within the same time interval; parallelism means multiple tasks literally run simultaneously on different execution units. An asynchronous pipeline can be concurrent even on a single CPU core.

## 2. Pipeline Parallelism Across Stages

In a pipeline, each stage may have an input queue and one or more workers. When an item completes stage A, it moves to stage B; meanwhile stage A can begin the next item.

```mermaid
flowchart LR
    S["Source"] --> Q1["Queue 1"]
    Q1 --> A["Stage A<br/>read"]
    A --> Q2["Queue 2"]
    Q2 --> B["Stage B<br/>transform"]
    B --> Q3["Queue 3"]
    Q3 --> C["Stage C<br/>write"]
    C --> D["Sink"]
```

For example, suppose:

- The read stage takes 2 ms per record;
- The transform stage takes 5 ms;
- The write stage takes 3 ms.

If a single record is processed end-to-end sequentially, its ideal processing time is:

\[
L = 2 + 5 + 3 = 10\ \text{ms}
\]

With a pipeline overlapping the three stages, a single record still traverses all three stages, so its latency remains approximately the sum of stage times (excluding queues and overhead). Yet once the pipeline is full, one record can complete every 5 ms if the transform stage is the bottleneck and other stages have sufficient capacity. Long-term throughput is bounded by the slowest stage.

With one worker per stage and service time s_i for stage i, the ideal capacity of that stage is:

\[
\mu_i = \frac{1}{s_i}
\]

Maximum pipeline throughput is bounded by:

\[
X \leq \min_i(\mu_i)
      = \frac{1}{\max_i(s_i)}
\]

In the example, stage capacities are 500, 200, and roughly 333 records/sec, respectively. The transform stage caps the pipeline at roughly 200 records/sec under ideal conditions.

### Increasing Workers for a Stage

If stage B has m_B identical workers and work can be split independently, its ideal capacity can increase close to m_B/s_B. With m_i workers per stage:

\[
X \leq \min_i\left(\frac{m_i}{s_i}\right)
\]

This is an ideal bound assuming workers do not contend for resources and data transfer overhead is negligible. In real systems, adding workers may not raise throughput if the bottleneck lies in a database, network, lock, or another stage.

### When Is Pipeline Parallelism Useful?

- Stages have substantial processing time and can overlap.
- Stages use different resources, e.g., I/O reading, CPU processing, network writing.
- The source provides many items or batches so earlier stages can keep working while later stages process older items.
- Data can flow through queues without breaking required ordering semantics.

Pipeline parallelism is less useful when there is only one item with strictly sequential dependencies, or when a downstream stage must wait for an entire batch from the upstream stage before starting. In such cases, there is little independent work to overlap.

## 3. Data Parallelism Across Partitions

Data parallelism keeps the same transformation while splitting the input set into partitions. Each worker receives a partition and runs the same logic:

```text
Input: [r1, r2, r3, r4, r5, r6, r7, r8]

Partition 1: [r1, r2] -> Worker 1 -> result 1
Partition 2: [r3, r4] -> Worker 2 -> result 2
Partition 3: [r5, r6] -> Worker 3 -> result 3
Partition 4: [r7, r8] -> Worker 4 -> result 4

Final result = merge/reduce partition results
```

If per-element processing is independent, each worker can operate without synchronizing with other workers for each record. When a global result is needed, local results are combined via reduce/aggregate.

### Choosing a Partitioning Strategy

| Strategy | Split Mechanism | Advantages | Risks/Limitations |
| --- | --- | --- | --- |
| Round-robin | Alternate elements across partitions | Fairly even counts when per-element cost is similar | Hard to preserve locality or per-key order |
| Hash partitioning | hash(key) mod N | Items with the same key land in the same partition | Hot keys can skew partitions; changing N changes mapping |
| Range partitioning | Split by value intervals | Can preserve range order and support range queries | Skewed data distribution overloads one range |
| Fixed-size chunk | Split into fixed-size batches | Simple, easy to control batch size | Uneven per-element cost still causes skew |
| Dynamic work queue | Workers pull the next partition when idle | Adapts well when task durations vary | Must manage retries, ordering, and unique task claiming |

If records sharing the same `accountId` must be updated in order, hash partitioning by `accountId` routes them to the same logical partition. Splitting round-robin could let two events for the same account run in parallel and apply updates out of order.

### Partitioning Does Not Mean Every Partition Is Always Independent

Before splitting data, identify dependencies:

- If items are independent, split freely and merge results.
- If dependencies exist per key, route the same key to the same partition or synchronize the corresponding state.
- If a global aggregate is required, a reduce/merge phase is usually needed after local processing.
- If global order is required, a sorting step or sequence protocol is needed; partitioning alone does not create global order.

## 4. Combining Pipeline Parallelism and Data Parallelism

Both styles often complement each other. We can scale a stage with multiple workers while overlapping different stages:

```mermaid
flowchart LR
    S["Source"] --> Q1["Queue"]
    Q1 --> R1["Read worker 1"]
    Q1 --> R2["Read worker 2"]
    R1 --> Q2["Transform queue"]
    R2 --> Q2
    Q2 --> T1["Transform worker 1"]
    Q2 --> T2["Transform worker 2"]
    Q2 --> T3["Transform worker 3"]
    T1 --> Q3["Write queue"]
    T2 --> Q3
    T3 --> Q3
    Q3 --> W1["Write worker"]
    W1 --> D["Sink"]
```

This is a pipeline in which:

- Read, transform, and write are sequential stages linked by data dependencies;
- The transform stage has three workers running the same transform on different items;
- Queues decouple stages to allow overlap and absorb short bursts.

Such a configuration can increase throughput if transform is the bottleneck and the three workers actually have enough CPU/memory. If the bottleneck is the write sink, adding workers to the transform stage merely lengthens the write queue.

### Stage Capacity Calculation Example

| Stage | Time per item/worker | Workers | Ideal Capacity |
| --- | ---: | ---: | ---: |
| Read | 2 ms | 1 | 500 items/s |
| Transform | 5 ms | 3 | 600 items/s |
| Write | 3 ms | 1 | ~333 items/s |

Maximum pipeline throughput under simplified assumptions is bounded by:

\[
X \leq \min(500,600,333) = 333\ \text{items/s}
\]

The write stage is the bottleneck. Adding more transform workers will not push the pipeline past 333 items/s. It may be necessary to optimize the sink, increase write capacity, or batch writes if the target contract allows.

### Batching or Per-Item Processing?

Batching can reduce per-call service or database write overhead. However, overly large batches increase latency, memory usage, and wait time to fill a batch. Overly small batches let coordination cost dominate. Choose batch size based on:

- Maximum batch collection wait time;
- Payload size and memory budget;
- Downstream parallel processing capability;
- Ordering and atomicity semantics;
- Retry behavior if a batch fails.

## 5. Scheduling: Who Runs, When, and on Which Resources?

Scheduling in dataflow decides which actor/task runs once dependencies are ready and resources can be allocated. With two dimensions of parallelism, the scheduler must decide both:

1. **Inter-stage scheduling:** when to move data from an earlier stage's queue to the next stage, and how many workers to allocate per stage.
2. **Inter-partition scheduling:** which partition a worker processes next, and which partitions require ordering or affinity.

### Static Scheduling vs. Dynamic Scheduling

**Static scheduling** determines a schedule or assignment before running, based on the graph and known parameters. It works well when workloads and dependencies are stable, such as SDF graphs with fixed production/consumption rates. Static schedules reduce coordination overhead and aid buffer sizing.

**Dynamic scheduling** selects work at runtime based on queues, worker status, token readiness, and current load. It suits workloads with variable execution times, data-driven task spawning, or distributed environments. In return, it requires managing overhead, fairness, retries, and state.

A system can use static scheduling at the topology level and dynamic scheduling at the task/partition level. For instance, a pipeline has three fixed stages, while transform-stage workers pull partitions from a shared queue.

### Common Assignment Policies

- **Round-robin:** assign tasks to workers in rotation. Simple when tasks are relatively uniform.
- **Work stealing:** idle workers pull tasks from another worker's queue. Useful when processing times vary.
- **Affinity scheduling:** pin a key/partition to a worker or state shard to preserve locality and minimize state movement.
- **Priority scheduling:** prioritize tasks by deadline, job type, or criticality; must prevent starvation of low-priority tasks.
- **Batch scheduling:** group multiple items into one unit to reduce overhead, trading off higher batching latency.

No single policy fits all workloads. Choose based on processing cost, ordering needs, local state, latency, and fairness.

## 6. Queues, Backpressure, and Rate Balancing

Queues between stages decouple processing rates, yet can also mask bottlenecks. If stage A produces data faster than stage B consumes it, the queue between them grows:

```mermaid
flowchart LR
    A["Stage A<br/>500 items/s"] --> Q["Queue<br/>growing"]
    Q --> B["Stage B<br/>200 items/s"]
```

In this example, input exceeds stage B's capacity by about 300 items/s. If the queue is unbounded, memory can grow without limit and latency climbs steadily.

**Backpressure** signals upstream to throttle data emission when downstream cannot keep up. Depending on the framework, this may be item-count demand, bounded channels, semaphores, concurrency limits, or admission rejection.

Principles:

- Use bounded queues sized for payload weight and acceptable wait times.
- When a queue is full, define clear behavior: block the producer, reduce demand, reject, spill to disk, or drop per policy.
- Do not treat increasing buffer size as a long-term throughput fix if the consumer is persistently slower than the producer.
- Measure queue depth, wait time, enqueue/dequeue rates, and backpressure duration.
- Limit active partitions/tasks to avoid opening too many states and connections at once.

### Bounded Concurrency Does Not Mean Bounded Queue

Limiting running tasks protects active execution resources, but if the application still creates millions of futures and pushes them into an unbounded queue, memory can still run out. Control **admission**, **running task count**, and **pending task count** together.

With Java `CompletableFuture`, the default executor of `supplyAsync` is not a backpressure mechanism. `CompletableFuture` also does not automatically limit how many futures are created. Applications need semaphores, bounded executors, demand-aware publishers, or explicit admission control.

In Reactive Streams, a subscriber uses `request(n)` to signal how many additional items it is ready to receive. This demand throttles the flow between publisher and subscriber; it **does not automatically determine how many workers run in parallel**. An async operator may independently bound active inner tasks and prefetch counts. If each item spawns multiple subtasks, concurrency of those subtasks must also be bounded so external demand does not amplify into unbounded internal work. Libraries often provide parallel operators or concurrency parameters, though naming and demand propagation vary; check the contract of the library in use.

## 7. Ordering and State Under Partitioning

Data parallelism can change completion order. If partitions are independent and output only needs a collection of results, global order may not need restoration. If ordering by key or position is required, embed that requirement into both partitioning and merging.

| Requirement | Appropriate Design |
| --- | --- |
| Order per `accountId` | Hash partition by `accountId`, process sequentially per key/partition |
| Order unnecessary, only sum needed | Aggregate locally then reduce results |
| Original input order needed | Attach sequence/index, reorder at merge point |
| Large keyed state | Partitioned state store, manage TTL/checkpoints |
| Join data from multiple sources by key | Co-partition by the same key or shuffle to a common partition |

### Data Skew

If one partition holds much more data or hotter keys than others, some workers finish early while the worker holding the heavy partition remains busy. This is **data skew**. Adding workers does not automatically solve it if the heavy partition cannot be subdivided or a single key requires sequential execution.

Measures can include:

- Choosing a partition key aligned with actual distribution;
- Splitting large partitions or using a dynamic work queue for independent tasks;
- Handling hot keys with a two-stage strategy (partial aggregate then merge) if the combiner permits;
- Tracking processing time, size, and queue depth per partition;
- Preserving per-key order/state when business rules require it.

Do not change a partition key solely to balance load while forgetting that doing so can break key affinity or state ordering.

## 8. Java 17 Example: Pipeline Stage Parallelism with CompletableFuture

The following code creates a dependency chain per order: read → normalize → write. Each stage uses a separate executor. Stages of **the same order** run according to dependency relations; meanwhile, multiple orders can concurrently occupy different stages.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class StageParallelismDemo {
    record RawOrder(String id, String rawAmount) {}
    record Order(String id, long amountCents) {}

    static RawOrder read(String id) {
        return new RawOrder(id, "1250");
    }

    static Order normalize(RawOrder raw) {
        return new Order(raw.id(), Long.parseLong(raw.rawAmount()));
    }

    static String write(Order order) {
        return "saved:" + order.id() + ":" + order.amountCents();
    }

    public static void main(String[] args) {
        ExecutorService readPool = Executors.newFixedThreadPool(2);
        ExecutorService transformPool = Executors.newFixedThreadPool(3);
        ExecutorService writePool = Executors.newFixedThreadPool(2);

        try {
            List<String> ids = List.of("O-1", "O-2", "O-3", "O-4");

            List<CompletableFuture<String>> jobs = ids.stream()
                .map(id -> CompletableFuture
                    .supplyAsync(() -> read(id), readPool)
                    .thenApplyAsync(StageParallelismDemo::normalize,
                        transformPool)
                    .thenApplyAsync(StageParallelismDemo::write,
                        writePool))
                .toList();

            // Wait for all jobs; list preserves initial ID order.
            CompletableFuture.allOf(
                jobs.toArray(new CompletableFuture<?>[0])
            ).join();

            List<String> results = jobs.stream()
                .map(CompletableFuture::join)
                .toList();

            results.forEach(System.out::println);
        } finally {
            readPool.shutdown();
            transformPool.shutdown();
            writePool.shutdown();
        }
    }
}
```

Illustrative output:

```text
saved:O-1:1250
saved:O-2:1250
saved:O-3:1250
saved:O-4:1250
```

Points to observe:

1. `thenApplyAsync` transitions each step onto the corresponding stage's executor.
2. Each order must complete read before normalize, and only then write.
3. While order O-1 is in the write stage, O-2 may be in transform and O-3 in read.
4. `allOf` is a barrier waiting for all futures. Collecting results along the `jobs` list preserves the list's input order, not completion order.

This is a small example illustrating how to express a pipeline. Executors created via `newFixedThreadPool` use unbounded waiting queues; do not copy this configuration for heavy loads without admission control. `CompletableFuture` does not provide built-in backpressure; production systems must bound accepted requests and pending tasks per stage.

## 9. Java 17 Example: Data Partition Parallelism

The following example applies the same transformation/aggregation across chunks of a list. Each chunk is a partition submitted to a worker pool; local results are summed together:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PartitionParallelismDemo {
    static List<List<Integer>> partition(List<Integer> input, int size) {
        List<List<Integer>> parts = new ArrayList<>();
        for (int start = 0; start < input.size(); start += size) {
            int end = Math.min(start + size, input.size());
            parts.add(List.copyOf(input.subList(start, end)));
        }
        return parts;
    }

    static long processPartition(List<Integer> values) {
        // The same computation runs on each partition.
        return values.stream()
            .filter(value -> value % 2 == 0)
            .mapToLong(value -> (long) value * value)
            .sum();
    }

    public static void main(String[] args) {
        List<Integer> input = List.of(
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
        );
        List<List<Integer>> partitions = partition(input, 3);

        ExecutorService workers = Executors.newFixedThreadPool(4);
        try {
            List<CompletableFuture<Long>> partials = partitions.stream()
                .map(part -> CompletableFuture.supplyAsync(
                    () -> processPartition(part), workers
                ))
                .toList();

            CompletableFuture.allOf(
                partials.toArray(new CompletableFuture<?>[0])
            ).join();

            long total = partials.stream()
                .mapToLong(CompletableFuture::join)
                .sum();

            System.out.println("Partitions: " + partitions);
            System.out.println("Partial sums: " + partials.stream()
                .map(CompletableFuture::join).toList());
            System.out.println("Total: " + total);
        } finally {
            workers.shutdown();
        }
    }
}
```

Output:

```text
Partitions: [[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11, 12]]
Partial sums: [4, 52, 64, 244]
Total: 364
```

Here, every partition runs the same `processPartition` on different elements. Local aggregates can be combined via addition because integer addition in a non-overflowing domain is associative. The `partials` list preserves original partition order; when only the final sum is needed, that order does not affect the value.

In practice, weigh partition size against coordination cost. Overly small chunks increase task count and overhead; overly large chunks can cause skew and reduce load-balancing ability. The example uses `long`; data that risks exceeding type bounds requires an overflow policy or a suitable numeric type.

## 10. Combining Both Parallelism Styles

A real application can use a multi-stage pipeline where each stage itself has multiple partition workers:

```text
Source
  -> Read stage (2 workers)
  -> Normalize stage (4 workers, partition by customerId)
  -> Aggregate stage (3 workers, keyed state)
  -> Write stage (2 workers, batched sink)
```

This design raises several questions:

- Do workers in the same stage actually process independently?
- Do stages share the same partition key, or must data be shuffled between stages?
- When changing partition count, how is state migrated or repartitioned?
- Is per-key order needed across multiple stages?
- Which stage is the bottleneck and which queue is accumulating?
- Can aggregate results be merged in parallel or must merging be sequential?

### When Shuffling Is Needed Between Stages

The read stage may be partitioned by `sourceId`, whereas the aggregate stage must be partitioned by `customerId`. In that case, data must be **repartitioned/shuffled** so all records for the same customer route to the same logical partition. Shuffling incurs serialization, network, and buffering costs and can alter arrival order.

If the next stage requires keyed state, shuffling is part of correctness rather than mere optimization. After a shuffle, keys and sequences/versions are needed to preserve proper semantics.

### Balancing Worker Counts by Bottleneck

Not every stage needs the same number of workers. Measure:

- Service time and throughput of each stage;
- CPU, memory, I/O, and network utilization;
- Queue depth and queue wait time between stages;
- Partition size, skew, and longest processing time;
- Retries, timeouts, cancellations, and error rates.

Then allocate workers according to required capacity. If an I/O stage is waiting on network calls, adding workers may help up to a point; if a CPU stage is already saturated, adding workers can worsen CPU contention.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding workers to a non-bottleneck stage | Downstream queues still grow; resources wasted | Measure capacity and queues per stage before scaling |
| Splitting data while ignoring per-key dependencies | Out-of-order state updates or race conditions | Partition by key or synchronize state |
| Using unbounded queues between stages | Memory and latency grow uncontrollably | Bounded queues, admission control, and backpressure |
| Making partitions too small | High scheduling/serialization overhead | Pick chunk size balancing overhead and distribution |
| Making partitions too large | Skew; idle workers wait on heavy worker | Dynamic task queues or appropriately sized work splits |
| Preserving unnecessary global order | Buffers grow, head-of-line blocking | Preserve order only within the scope business requires |
| Combining partial results with a non-associative operator | Results change when worker count changes | Use associative combiners or keep sequential order |
| Creating many futures without admission limits | Executor queues and heap grow | Bound both running and pending tasks |
| Retrying without idempotency | Side effects or aggregates counted twice | Idempotency keys, deduplication, and checkpoints |
| Changing partition count without handling state | Lost locality or corrupted state partitioning | Repartition state with clear versions/checkpoints |

## 12. Self-Check Exercises

**Question 1.** A pipeline has read, transform, and write stages. While order A is being written, order B is being transformed. Which kind of parallelism is this?

*Answer:* Pipeline parallelism: different stages work simultaneously on different items.

**Question 2.** Four workers execute the same transaction filter, each receiving a different partition. Which kind of parallelism is this?

*Answer:* Data/partition parallelism: the same transformation is applied across multiple partitions.

**Question 3.** Stage A handles 1,000 items/s, stage B handles 400 items/s, and stage C handles 700 items/s. What is the pipeline throughput limit with one worker per stage in an ideal model?

*Answer:* At most 400 items/s, because stage B is the bottleneck. If input stays at 1,000 items/s, the queue before B will grow without backpressure or throttling.

**Question 4.** Events with the same `accountId` update an account balance. Can they be split round-robin for parallel workers?

*Answer:* Not safely if update order per account matters. Partition by `accountId` or use appropriate synchronization/sequencing.

**Question 5.** A stage has three workers, yet one partition accounts for 80% of the data. Why does throughput fail to scale nearly threefold?

*Answer:* Data skew makes the worker handling the heavy partition the bottleneck while the other workers sit idle. Revisit the key/partitioning scheme or use partial aggregation if the combiner permits.

**Question 6.** Does creating 100,000 `CompletableFuture` instances with a 4-worker fixed thread pool guarantee bounded memory?

*Answer:* No. A fixed thread pool bounds thread count, but its default waiting queue is unbounded. Admission control/bounded queues or bounded batching is required.

## Takeaways

**Pipeline parallelism** allows different stages to overlap processing across multiple items; **data/partition parallelism** allows multiple workers to apply the same transformation to independent data chunks. A robust pipeline often combines both: stages are linked by dependencies, while inside a stage multiple partition workers can operate.

To improve performance while preserving semantics, identify bottlenecks, choose partitioning keys and strategies, allocate workers to stage capacity, control queues/backpressure, enforce ordering only within the required scope, and manage state/retries. More workers only help when work can genuinely be subdivided and downstream resources can absorb the increased processing rate.
