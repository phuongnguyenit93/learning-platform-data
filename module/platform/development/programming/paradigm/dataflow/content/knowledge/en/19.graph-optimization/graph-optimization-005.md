# Splitting Operators to Increase Parallelism and Isolate Slow Nodes

In **dataflow programming**, a pipeline is represented as a graph of operators and data edges. An operator may perform CPU transformations, call an API, read a database, write files, or aggregate state. If one node is significantly slower than the rest, it can become a bottleneck: upstream queues grow, workers stay occupied for long durations, and overall pipeline throughput drops.

**Operator splitting** reorganizes the graph so part of the work can run in parallel or use dedicated execution resources. You can create multiple instances of an independent operator, partition data by key/partition, or split a composite operator into smaller stages separated by asynchronous boundaries. When a slow node sits in its own stage with controlled concurrency and queues, it rarely starves faster stages of workers.

Operator splitting does not automatically speed up every pipeline. It can increase queue, serialization, context-switching, and coordination overhead; stateful operators must also preserve state ownership, ordering, and consistency. This lesson shows how to identify bottlenecks, choose split boundaries, increase parallelism safely, isolate slow nodes with bulkheads and bounded queues, and verify results with metrics.

## 1. Identifying Bottlenecks in the Graph

Consider an order processing pipeline:

```mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> E["Enrich from API"]
    E --> C["Calculate totals"]
    C --> W["Write database"]
    W --> O["Output"]
```

Suppose average processing times are:

| Operator | Time per event | Characteristics |
| --- | ---: | --- |
| Validate | 2 ms | Lightweight CPU |
| Enrich from API | 120 ms | I/O, external service dependency |
| Calculate totals | 4 ms | CPU |
| Write database | 35 ms | I/O, connection-limited |

If the pipeline runs synchronously on the same execution thread, calling Enrich can block the worker throughout the API wait; fast upstream or downstream steps cannot proceed on that worker either. Splitting stages and executors frees CPU workers once CPU work finishes, while API waiting stays in a separate I/O pool.

Before splitting, measure each stage individually:

- **Service time:** processing time inside the operator.
- **Queue wait:** time an item waits before the operator starts.
- **Active concurrency:** number of tasks currently running or holding resources.
- **Throughput:** items completed per second.
- **Error/timeout rate:** rate of failures and timeouts.
- **p50/p95/p99 latency:** latency distribution, not just averages.

A steadily growing queue while the downstream stage is maximally busy is a classic bottleneck sign. If queues do not grow yet latency is high, either a single operator's service time is already excessive or an external dependency is slow.

## 2. Two Kinds of Operator Splitting

### 2.1. Replicating an Operator for Parallel Execution

An operator is replicated across multiple workers/instances to process independent data items:

```mermaid
flowchart TD
    S["Source"] --> P["Partition / dispatch"]
    P --> A["Operator instance 1"]
    P --> B["Operator instance 2"]
    P --> C["Operator instance 3"]
    A --> M["Merge"]
    B --> M
    C --> M
    M --> O["Downstream"]
```

For instance, three workers validate or transform different events concurrently. This increases parallelism when work is independent and resources can scale.

### 2.2. Splitting a Large Operator into Multiple Stages

A large operator may combine parsing, enrichment, calculation, and persistence. Splitting it into separate stages gives each part an appropriate executor, concurrency, queue, and timeout:

```mermaid
flowchart LR
    S["Source"] --> P["Parse / validate"]
    P --> Q1[("Bounded queue")]
    Q1 --> E["Slow API enrichment"]
    E --> Q2[("Bounded queue")]
    Q2 --> C["CPU calculation"]
    C --> W["Database write"]
```

Stage splitting creates clearer coordination and observability boundaries. It also enables resource isolation: a slow API need not occupy workers reserved for CPU calculation.

The two patterns can be combined: a stage is split out and then executed across multiple parallel instances.

## 3. Why Does Increasing Parallelism Increase Throughput?

Suppose an operator has average service time \(s\) seconds per event and \(p\) independent workers. Ideal capacity is approximately:

\[
\mu \approx \frac{p}{s}
\]

If one worker handles 50 ms/event:

\[
\mu_1=\frac{1}{0{,}05}=20\ \text{events/s}
\]

With four workers:

\[
\mu_4\approx\frac{4}{0{,}05}=80\ \text{events/s}
\]

This is an ideal estimate assuming independent work, no resource contention, and sufficient input. Actual capacity can be lower due to locks, cache contention, CPU saturation, network quotas, connection pools, or merge overhead.

### 3.1. Capacity of the Whole Pipeline

For a sequential pipeline of stages running with independent parallelism, stage i's capacity can be estimated as:

\[
\mu_i\approx\frac{p_i}{s_i}
\]

Sustainable pipeline throughput cannot exceed the capacity of the weakest stage:

\[
\mu_{\text{pipeline}}\leq\min_i(\mu_i)
\]

Example:

| Stage | Workers \(p_i\) | Service time \(s_i\) | Estimated capacity |
| --- | ---: | ---: | ---: |
| Validate | 4 | 2 ms | 2,000 events/s |
| API enrichment | 8 | 120 ms | 66.7 events/s |
| Calculate | 4 | 4 ms | 1,000 events/s |
| DB write | 4 | 35 ms | 114.3 events/s |

In this configuration, API enrichment has the lowest capacity. Adding workers to Validate or Calculate will not noticeably boost total throughput; optimize or scale the API stage, if the external service permits.

### 3.2. Limits Imposed by Sequential Portions

If part of the work cannot be parallelized, adding workers yields diminishing returns. Amdahl's law describes the ideal upper bound:

\[
Speedup(p)\leq\frac{1}{f+\frac{1-f}{p}}
\]

Where \(f\) is the non-parallelizable fraction and \(p\) is the number of workers. If 30% of the work is inherently sequential, no matter how many workers you add, speedup remains bounded by that 30% portion.

## 4. Isolating Slow Nodes with Bulkheads

A slow node can trigger cascading effects:

1. A worker picks up an event and calls a slow dependency.
2. The worker stays blocked waiting on I/O.
3. Fewer workers remain to handle new events.
4. Queues grow and latency propagates upstream.
5. When the dependency recovers, the large backlog can trigger a fresh burst.

**Bulkhead isolation** partitions resources into separate pools so failure or slowness in one group cannot exhaust the capacity of other groups.

```mermaid
flowchart TD
    S["Source"] --> CPU["CPU stage pool"]
    CPU --> Q[("Bounded handoff queue")]
    Q --> IO["Slow I/O stage pool"]
    IO --> D["External API"]
    IO --> R["Result stage"]
```

The CPU stage has its own worker pool; the I/O stage has its own pool and concurrency limit. When the API slows down, I/O workers may fill up, yet CPU workers can continue completing their work until the bounded handoff queue reaches capacity.

Bounded queues are critical. With an unbounded queue, the CPU stage keeps producing results faster than I/O consumes them, causing memory and queue wait to grow without bound. When the queue is full, backpressure or an admission policy must throttle upstream.

## 5. Choosing Stage Split Boundaries

Not every operator needs a separate executor or queue. Consider splitting at boundaries with distinct execution characteristics:

| Boundary | Reason to split |
| --- | --- |
| CPU-bound → I/O-bound | Avoid holding CPU workers while waiting on network/disk |
| Fast path → slow dependency | Isolate dependency timeouts and concurrency |
| Stateless → stateful | Route state cleanly by key |
| Light workload → heavy workload | Prevent heavy tasks from starving all workers |
| Core path → optional path | Allow degrading secondary branches under overload |
| Different tenants/priorities | Enforce separate quotas and fairness |
| Trust/security boundary | Limit access permissions and blast radius |

A good boundary usually has:

- A clear input/output contract.
- Independently measurable service time and queue wait.
- Appropriate retry, timeout, and cancellation policies.
- Limits on queued and in-flight work.
- Preservation of required ordering or state semantics.

### 5.1. Splitting by Execution Cost

CPU-bound operators should use worker pools sized to core count and CPU contention. I/O-bound operators can use concurrency higher than core count because tasks mainly wait on the network; however, concurrency must respect API quotas, connection pools, and memory.

Do not use one giant shared pool for all operators. A shared pool lets blocked I/O tasks consume workers needed by CPU tasks; conversely, an overly large CPU pool causes context switching and cache contention.

### 5.2. Splitting Optional Branches

An event may flow through both a core business branch and an analytics branch:

```mermaid
flowchart TD
    E["Order event"] --> P["Validate / commit order"]
    P --> C["Core response"]
    P --> A["Analytics enrichment"]
    A --> R["Analytics sink"]
```

If analytics slows down, do not let it hold workers or transactions of the core response when business rules allow decoupling. You can persist the event durably and process analytics asynchronously. However, splitting changes consistency and completion timing; define explicitly whether the core operation succeeds before or after the secondary branch finishes.

## 6. Stateless Operators and Stateful Operators

### 6.1. Stateless Operators

Stateless operators process each event independently without retaining state across events:

```text
event -> normalize -> validate -> map
```

These are the easiest to replicate. Events can be distributed round-robin or by partition across multiple instances.

### 6.2. Stateful Operators

Stateful operators maintain data per key or window:

```text
event(customerId, amount)
    -> state[customerId].total += amount
```

Events with the same key cannot be sent arbitrarily to independent workers without a state merge or synchronization mechanism. If each worker keeps a separate running total, results can become fragmented or lose updates.

A common approach is **keyed partitioning**:

\[
partition=\operatorname{hash}(key)\bmod P
\]

All events with the same key route to the same logical partition/owner. Different keys can be processed in parallel on different workers.

### 6.3. State During Scaling or Rebalancing

When increasing or decreasing workers, partition mappings can change. The runtime must:

- Snapshot/checkpoint partition state.
- Transfer state to the new owner.
- Coordinate source offsets with state checkpoints.
- Prevent two owners from writing state concurrently during handoff.
- Restore the correct schema/state version.

Scaling parallelism of a stateful operator is more involved than for a stateless operator because state ownership and recovery must be managed.

## 7. Fan-Out/Fan-In and Concurrency Limits

An operator can split one input into multiple child tasks (fan-out) and then gather results (fan-in):

```mermaid
flowchart TD
    I["Input record"] --> F["Fan-out"]
    F --> A["Task A"]
    F --> B["Task B"]
    F --> C["Task C"]
    A --> J["Join / fan-in"]
    B --> J
    C --> J
    J --> O["Combined result"]
```

Fan-out increases parallelism when child tasks are independent. Fan-in requires clear rules:

- Wait for all results or only mandatory ones?
- If one branch fails, fail everything or return partial results?
- Does a slow branch timing out cancel the other branches?
- Must results retain input order or is completion order acceptable?
- Is there a cap on child tasks to prevent work explosion?

If every event spawns 100 child tasks at 1,000 events/second, the pipeline generates 100,000 tasks/second. Use bounded fan-out, semaphores, or batching to cap outstanding work.

## 8. Queues, Backpressure, and Full-Stage Behavior

A queue between two operators absorbs temporary rate mismatches and provides an execution boundary. A queue does not increase the sustainable capacity of a consumer.

If arrival rate is \(\lambda\) and service rate is \(\mu\), when \(\lambda>\mu\) persistently, backlog grows roughly at:

\[
\frac{dQ}{dt}\approx\lambda-\mu
\]

Therefore, each handoff queue needs explicit capacity and an overflow policy:

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| Block/backpressure | Producer waits for capacity | Pressure can propagate upstream |
| Timed offer | Waits up to a timeout, then reports failure | Bounding queue wait time |
| Reject | Refuses new tasks | Caller can retry or return an error |
| Drop | Discards data per rules | Data loss is permitted by contract |
| Spill to durable storage | Offloads backlog to broker/storage | Must retain data through overload periods |

Never use drop for transactional or mandatory audit data. With blocking queues, avoid blocking an event loop or the sole worker responsible for draining the queue; otherwise deadlock can occur.

### 8.1. Bounded Queues and Bulkheads

A slow stage might have:

- 2 workers calling the API.
- 6 requests waiting in the queue.
- Total maximum 8 outstanding requests.

Once 8 is reached, the stage accepts no more. Upstream must wait, throttle, write a durable backlog, or fail per policy. This bounds the blast radius of a slow dependency.

### 8.2. Avoid Overly Deep Queues

Deep queues increase memory usage and queue wait times. If the latency budget is 500 ms yet the queue creates multi-second waits, expanding capacity only keeps already-expired work queued. Size queue capacity for both your memory budget and your latency budget.

## 9. Ordering, Partitioning, and Semantics

Splitting operators can change completion order:

```text
Input order:       A, B, C
Completion order:  B, C, A
```

If downstream requires global order, add sequence numbers and a bounded reorder buffer, or a sequential stage to emit results in order. The reorder buffer must also be bounded because a stalled early task can block subsequent results.

Many systems only require per-key ordering:

- Events for the same account execute sequentially.
- Different accounts run in parallel.
- Sinks use versions to reject stale updates arriving after newer ones.

Partitioning by key achieves this if every event for a key routes deterministically and has a single valid owner at any time.

### 9.1. Side Effects and Retries

If an operator calls a payment API or writes data, retries can duplicate side effects. Ensure:

- Idempotency keys for logical operations.
- Versions/sequences to prevent stale overwrites.
- Timeouts and retry budgets.
- Clear commit/ACK timing.
- Cancellation is never assumed to roll back an already-dispatched side effect.

Stage splitting does not automatically guarantee exactly-once behavior. It only alters topology and concurrency; side-effect semantics still require explicit design.

## 10. Optimizing Operators Without Over-Splitting

Every stage boundary carries overhead:

- Queue enqueue/dequeue.
- Context switches and scheduling.
- Serialization/deserialization across processes or networks.
- Payload copies and higher memory pressure.
- Coordination, metrics, and tracing.
- Handoff latency.

Small, cheap operators that always run together can be **fused** into one stage to reduce overhead:

```mermaid
flowchart LR
    A["Map"] --> B["Filter"] --> C["Project"]
    D["Fused operator"]
    A -. "combine" .-> D
    B -. "combine" .-> D
    C -. "combine" .-> D
```

Conversely, split when:

- An operator is slow or has highly variable latency.
- CPU-bound and I/O-bound work need separate pools.
- Dependency concurrency must be capped.
- Optional branches need failure isolation.
- Stages have different scaling profiles.
- Independent observability or retry/timeout policies are required.

The objective is to pick just enough boundaries to manage resources effectively, not to maximize operator count.

## 11. Java Example: Splitting a CPU Stage and a Slow I/O Stage

The Java 17 example below uses two separate executors:

- The CPU stage has 4 workers to transform data.
- The slow I/O stage has 2 workers and a bounded queue of 6 items.
- A semaphore limits total in-flight work across the pipeline to 8.
- The producer submits only when a permit is available; permits are released when the slow stage finishes.

This applies backpressure to the producer when the pipeline fills, while CPU workers never block waiting directly on the slow API. Slow I/O has its own pool so it does not starve CPU workers.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class OperatorIsolationDemo {
    record Event(int id, String customerId, long amountCents) {}

    record EnrichedEvent(
            int id,
            String customerId,
            long amountCents,
            long score
    ) {}

    private static final AtomicInteger threadNumber =
            new AtomicInteger();
    private static final AtomicInteger completed =
            new AtomicInteger();

    private static ThreadFactory namedFactory(String prefix) {
        return task -> new Thread(
                task, prefix + "-" + threadNumber.incrementAndGet());
    }

    private static final ThreadPoolExecutor CPU_POOL =
            new ThreadPoolExecutor(
                    4, 4, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(8),
                    namedFactory("cpu"),
                    new ThreadPoolExecutor.AbortPolicy());

    private static final ThreadPoolExecutor SLOW_IO_POOL =
            new ThreadPoolExecutor(
                    2, 2, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(6),
                    namedFactory("slow-io"),
                    new ThreadPoolExecutor.AbortPolicy());

    // At most 8 jobs exist across both stages (running or queued).
    private static final Semaphore PIPELINE_SLOTS =
            new Semaphore(8);

    private static EnrichedEvent cpuTransform(Event event) {
        long score = 0;
        for (int i = 0; i < 20_000; i++) {
            score += (event.amountCents() + i) % 97;
        }
        return new EnrichedEvent(
                event.id(),
                event.customerId(),
                event.amountCents(),
                score);
    }

    private static void slowIo(EnrichedEvent event) {
        try {
            // Replace with an actual bounded API/database call.
            Thread.sleep(80);
            completed.incrementAndGet();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    private static CompletableFuture<Void> submit(Event event)
            throws InterruptedException {
        PIPELINE_SLOTS.acquire();
        try {
            return CompletableFuture
                    .supplyAsync(
                            () -> cpuTransform(event), CPU_POOL)
                    .thenAcceptAsync(
                            OperatorIsolationDemo::slowIo, SLOW_IO_POOL)
                    .whenComplete(
                            (ignored, error) -> PIPELINE_SLOTS.release());
        } catch (RuntimeException ex) {
            PIPELINE_SLOTS.release();
            throw ex;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        List<Event> events = new ArrayList<>();
        for (int i = 1; i <= 24; i++) {
            events.add(new Event(
                    i, "customer-" + (i % 4), i * 1_000L));
        }

        List<CompletableFuture<Void>> futures = new ArrayList<>();
        try {
            for (Event event : events) {
                // Blocks the producer when all 8 pipeline slots are occupied.
                futures.add(submit(event));
            }

            CompletableFuture.allOf(
                    futures.toArray(CompletableFuture[]::new)).join();
        } finally {
            CPU_POOL.shutdown();
            SLOW_IO_POOL.shutdown();
            CPU_POOL.awaitTermination(10, TimeUnit.SECONDS);
            SLOW_IO_POOL.awaitTermination(10, TimeUnit.SECONDS);
        }

        System.out.println("completed=" + completed.get());
        System.out.println("pipelineSlotsAvailable="
                + PIPELINE_SLOTS.availablePermits());
    }
}
```

Save as `OperatorIsolationDemo.java`, compile and run on JDK 17+:

```text
javac OperatorIsolationDemo.java
java OperatorIsolationDemo
```

Output when all tasks succeed:

```text
completed=24
pipelineSlotsAvailable=8
```

Execution order and individual event completion times vary because the two stages run concurrently. The completed count and released permit count after pipeline termination can be verified deterministically.

### Example Analysis

- `CPU_POOL` and `SLOW_IO_POOL` are separate, so slow I/O never occupies CPU workers.
- The slow stage's queue holds 6 slots; plus 2 running workers gives a capacity of 8.
- `PIPELINE_SLOTS` caps total running or queued jobs across both stages at 8.
- The producer calls `acquire()` before submitting; once 8 jobs exist, the producer waits until one finishes.
- `whenComplete` returns the permit whether the stage completes normally or exceptionally.
- Bounded queues and the semaphore prevent unbounded work accumulation on the heap.

This example runs in a single JVM rather than a distributed flow-control protocol. In production, add API timeouts, bounded retries, per-stage metrics, cancellation, graceful shutdown, and idempotency for side effects. If the slow stage calls multiple dependencies with different quotas, each dependency needs its own concurrency budget.

## 12. Observing Each Stage After Splitting

After splitting, measure each stage individually to see whether the bottleneck moved:

| Metric | Meaning |
| --- | --- |
| `operator_input_rate` | Event arrival rate entering the stage |
| `operator_output_rate` | Event completion rate leaving the stage |
| `operator_service_time` | Processing time inside the stage |
| `operator_queue_depth` | Number of waiting events |
| `operator_queue_wait` | Wait time before execution starts |
| `operator_active_workers` | Number of active workers |
| `operator_rejected_total` | Number of rejected tasks |
| `operator_error_total` | Error count per stage |
| `operator_timeout_total` | Timeout count |
| `operator_in_flight` | Running/queued tasks per scope |
| `backpressure_time` | Time the producer is throttled |
| `downstream_latency` | External dependency latency |

### Reading Metrics

- Stage queue grows steadily while active workers stay maxed out: the stage likely lacks capacity.
- Service time increases while queue stays small: a dependency or internal logic is slowing down.
- Low CPU, full I/O pool: likely waiting on external dependencies.
- High CPU and growing queue at a CPU stage: profile the algorithm or add workers within core limits.
- Queue shrinks yet end-to-end latency rises: inspect queue waits in other stages, retries, and fan-in.
- After scaling one stage, the bottleneck may shift to the next stage; re-measure the full graph.

Never use high-cardinality labels such as individual order IDs or customer IDs in metrics. Use operator names, partitions, tenant tiers, or dependency classes; trace individual events with logs or distributed traces.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding workers to every stage | CPU, connection, and memory contention | Measure per-stage capacity and scale only the bottleneck |
| Sharing one pool for CPU and I/O | Slow tasks starve fast tasks of workers | Bulkhead with separate executors |
| Splitting stages with unbounded queues | Unbounded backlog and heap growth | Bounded queues and backpressure |
| Deepening queues to hide bottlenecks | Latency rises while throughput stays flat | Increase service capacity or lower arrival rate |
| Splitting stateful operators arbitrarily | Duplicate state, lost updates, or wrong results | Partition by key and manage state ownership |
| Unbounded fan-out | Child task explosion | Semaphores, bounded fan-out, or batching |
| Ignoring ordering | Completions arrive out of business order | Sequence numbers, per-key ordering, or a reorder stage |
| Non-idempotent retries | Duplicate side effects | Idempotency keys and versions |
| Too many async boundaries | Queue/scheduling overhead and higher latency | Fuse small, cheap operators that always belong together |
| Not measuring per stage | Bottleneck shifts unnoticed | Operator-level metrics and tracing |

## 14. Practice Exercises

### Exercise 1 — Identifying the Bottleneck

A pipeline has Validate 3 ms, API enrichment 150 ms, Transform 5 ms, and DB write 40 ms. If each stage has one worker, which stage has the lowest capacity?

**Hint:** API enrichment has the highest service time and roughly 6.7 events/s capacity with one worker, assuming no internal overlap.

### Exercise 2 — Increasing Parallelism

API enrichment has a provider limit of 100 concurrent requests. Should you increase the pool from 100 to 300 workers to raise throughput?

**Hint:** No, if the quota remains 100. Keep a matching concurrency budget; extra workers only create queued requests or quota errors.

### Exercise 3 — Stateless or Stateful?

An operator normalizing JSON can be replicated easily. What condition does an operator computing sums per `accountId` require before replication?

**Hint:** Partition by `accountId` so all events for a key reach the right owner, or use a state store/atomic updates with proper merge rules.

### Exercise 4 — Choosing Queue Capacity

A slow stage has 2 workers and a queue of 6 items. What is the maximum total outstanding work of the stage if there is no other prefetching?

**Hint:** 8 (2 active + 6 queued). When full, apply backpressure, reject, or spill per contract.

### Exercise 5 — Ordering After Fan-Out

Inputs A, B, C are processed concurrently and finish B, C, A. Downstream requires the original order. What mechanism must be added?

**Hint:** Attach sequence numbers and a bounded reorder buffer; or partition/serialize within the scope requiring order.

### Exercise 6 — Splitting an Optional Branch

An order is already committed, yet the analytics service is slow. Should the order-creation request block waiting for analytics to finish?

**Hint:** If analytics is not part of the order's success condition, persist an event durably and process asynchronously. Define retries, observability, and eventual consistency semantics.

## 15. Operator Splitting Checklist

Before changing the graph, determine:

1. Which stage limits throughput or drives high p95/p99 latency?
2. Is the bottleneck CPU, I/O, locks, queues, state, or an external dependency?
3. Can stateless operators be replicated?
4. If stateful, how are partition keys and state ownership guaranteed?
5. Should CPU-bound and I/O-bound work be split into separate executors?
6. Does the new boundary need a bounded queue, and at what capacity?
7. Is the backpressure/overflow policy block, reject, drop, or durable spill?
8. Must ordering be preserved globally or only per key?
9. Do fan-out/fan-in steps have limits and timeouts?
10. Are retries, cancellation, and side effects idempotent?
11. Should small operators be fused to cut handoff overhead?
12. Which metrics prove throughput increased and latency fell without raising errors?

## 16. Summary

**Operator splitting** increases parallelism by replicating independent work or breaking a large operator into stages with dedicated execution resources. **Isolating slow nodes** via separate executors, bounded queues, and concurrency caps keeps a slow dependency from monopolizing pipeline workers.

Start from per-stage metrics, locate the real bottleneck, and pick appropriate partitioning or asynchronous boundaries. Stateless operators replicate easily; stateful operators require key partitioning and state ownership. Queues must be bounded, backpressure must be intentional, and ordering, retries, and side effects must preserve semantics.

Splitting too little lets a slow node drag down the whole pipeline; splitting too much adds overhead and operational complexity. A well-designed graph balances **parallelism, isolation, state correctness, and coordination cost**.
