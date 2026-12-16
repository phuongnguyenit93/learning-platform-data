# Distinguishing Dataflow Description from Automatic Parallelism Guarantees

## Learning Objectives

After this lesson, learners can:

- Explain how a dataflow graph describes dependencies and data flow between operations.
- Distinguish concurrency, parallelism, and distributed execution.
- Distinguish independent nodes capable of running concurrently from nodes actually executed in parallel by a scheduler.
- Explain the roles of schedulers, executors, workers, threads, and resource limits.
- Accurately interpret execution semantics of CompletableFuture, Java Streams, and Flow/Reactive Streams.
- Identify when a CompletableFuture continuation runs inline versus when it is dispatched to an executor.
- Understand why parallel streams or reactive pipelines do not guarantee linear speedups.
- Design graphs with safe ordering, state, and side effects when branches run concurrently.
- Measure performance and verify actual parallelism rather than inferring it from graph shape.
- Implement a small DAG using CompletableFuture with separate executors for CPU and I/O.

In **Dataflow Programming**, programs are expressed as operations connected via dependencies and data edges. A node can run only when its required inputs are ready; nodes that do not depend on each other have the opportunity to run concurrently. However, describing two independent branches in a graph does not automatically spawn two threads, add CPU cores, or guarantee both branches execute at the exact same instant.

In Java, CompletableFuture, parallel Streams, and Flow/Reactive Streams offer ways to describe or coordinate asynchronous computations. Each API has its own contract. Designers must separate what an API guarantees from what a scheduler may do depending on resources, executors, data partitioning, and actual load.

The core idea is: **dataflow describes what data must exist before a step runs; the scheduler decides which ready steps run, where, and when**. Understanding this boundary prevents false expectations about speed, thread safety, and completion ordering.

## 1. What Does a Dataflow Graph Describe?

A dataflow graph consists of nodes and edges:

- Nodes describe operations that read, transform, combine, or write data.
- Edges describe dependencies and how an upstream node's output becomes a downstream node's input.
- A node becomes eligible to run only when its required dependencies are satisfied.

Example:

```mermaid
flowchart TD
    SRC["Read input"] --> NORM["Normalize"]
    NORM --> SPLIT["Create branches"]
    SPLIT --> PRICE["Calculate price"]
    SPLIT --> RISK["Calculate risk"]
    PRICE --> JOIN["Combine result"]
    RISK --> JOIN
    JOIN --> WRITE["Write output"]
```

PRICE and RISK both depend on SPLIT yet do not depend on each other. After SPLIT emits data, both branches can become ready. JOIN needs results from both branches and therefore waits for both.

### 1.1. Dependencies Are Not Threads

An edge from A to B means B requires output or completion from A per graph semantics. It does not mean:

- A and B must run on two different threads.
- Each node gets its own dedicated thread.
- Every graph edge is a network connection.
- Every ready node starts executing immediately.
- Two independent nodes definitely execute simultaneously.

A runtime can run A then B on the same thread, fuse multiple nodes into one operator chain, or dispatch them to different executors. None of that alters the graph's dependency logic.

### 1.2. Data Dependency vs. Control Dependency

A data dependency arises when a node requires a value produced by another node. A control dependency arises when a step may run only after a condition or control step completes.

For example, a payment-dispatch branch may run only if the validation step returns valid. Even if order data and payment configuration are already present, the validation outcome still gates which branch activates.

Graphs must represent all dependencies affecting outcomes. If a node reads a global variable or calls an external service without declaring that dependency, schedulers and caches cannot infer that true relationship.

### 1.3. DAGs and Cyclic Graphs

Many batch pipelines are modeled as DAGs (directed acyclic graphs). Nodes depend only on preceding nodes, allowing runtimes to find ready nodes in topological order.

Stream processing may feature feedback loops or dynamic graphs. Such runtimes require dedicated semantics for loops, epochs, state, and progress. Static DAG assumptions cannot be applied unchanged to every graph.

## 2. Concurrency, Parallelism, and Distributed Execution

These three concepts are related, not identical:

| Concept | Meaning | Example |
| --- | --- | --- |
| Concurrency | Multiple tasks have overlapping progress; runtime interleaves or coordinates them | One thread multiplexing multiple futures while waiting on I/O |
| Parallelism | Multiple tasks genuinely execute at the same instant across different cores/processors | Two CPU branches running on two cores |
| Distributed execution | Work executes across multiple processes or machines over a network | Two operators running on two worker hosts |

Concurrency can exist on a single core via interleaving. Parallelism requires simultaneous execution hardware. Distributed execution additionally involves network latency, serialization, partial failures, and coordination.

### 2.1. A Concurrent Graph Without Parallelism

A single-threaded executor can manage multiple tasks. While task A waits on I/O, the thread can run task B. Both tasks overlap in progress without executing CPU instructions simultaneously across two cores.

### 2.2. Parallelism Has Physical Limits

If 8 tasks are ready yet an executor has only 2 worker threads, at most two tasks run concurrently on that executor. If the machine provides only one CPU core, two CPU-bound tasks still time-share that core.

Adding tasks or adding graph nodes does not create extra cores. Raising parallelism can merely lengthen queues and increase context switching.

### 2.3. Distributed Does Not Mean Efficiently Parallel

Spreading operators across machines adds total hardware capacity, yet network data exchange carries costs. When outputs are small or computations are cheap, network shuffles can cost more than running sequentially on one worker.

Distributed graphs must also handle:

- Serialization and schema compatibility.
- Network timeouts/retries.
- Duplicate messages and ordering.
- State partitioning and checkpoints.
- Worker failures and rescheduling.
- Resource quotas across jobs.

## 3. From Ready Node to Executing Task

A scheduler conceptually performs:

1. Track dependencies for each node.
2. Move a node to the ready set once required inputs arrive.
3. Select tasks based on priority, fairness, locality, or policy.
4. Locate a worker/executor with available capacity.
5. Run the task and track completion/failure.
6. Once outputs are available, update downstream dependency status.

```mermaid
flowchart TD
    INPUT["Input becomes available"] --> READY["Node is ready"]
    READY --> QUEUE["Scheduler queue"]
    QUEUE --> RESOURCE{"Worker available?"}
    RESOURCE -->|Yes| RUN["Execute task"]
    RESOURCE -->|No| WAIT["Wait for capacity"]
    WAIT --> QUEUE
    RUN --> DONE["Complete / fail"]
    DONE --> NEXT["Update downstream dependencies"]
    NEXT --> READY
```

### 3.1. Ready Does Not Mean Running

A ready node is merely eligible to run. It may still wait due to:

- Exhausted thread pool workers.
- Exhausted CPU quota.
- Insufficient memory budget.
- Connection pool or rate limits reached.
- Scheduler prioritizing other tasks.
- Backpressure pausing upstream emission.

This explains why two independent branches may not start at the same time.

### 3.2. Task Fusion and Operator Chaining

Runtimes can fuse consecutive transformations into a single task or execution chain to cut scheduling and serialization overhead. A logical graph with many nodes may map to fewer physical tasks.

Conversely, one logical node can split into multiple subtasks to process partitions in parallel. Node counts in a diagram do not directly indicate thread or worker counts.

### 3.3. Resource Limits and Backpressure

Schedulers must respect CPU, memory, thread, network, connection, and external service quota limits. When downstream slows down, backpressure slows or pauses upstream emission.

Backpressure throttles work-in-progress. It adds no workers and is not a parallelism guarantee.

## 4. CompletableFuture: Dependency Graphs and Executors

CompletableFuture represents a future result and steps depending on it. It builds continuation graphs without allocating one thread per stage.

### 4.1. thenApply

thenApply transforms the prior stage's result using a synchronous function:

```java
CompletableFuture<Integer> normalized =
    source.thenApply(value -> value * 2);
```

For continuations without the Async suffix, the function may run on the thread completing the prior stage or the calling thread registering the continuation if already completed. Never assume thenApply always runs on a separate thread or always on the caller's thread.

If thenApply runs CPU-heavy or blocking code, it can occupy the completing thread and delay other continuations.

### 4.2. thenApplyAsync

thenApplyAsync submits the continuation to the default async execution facility or a specified executor:

```java
CompletableFuture<Integer> normalized =
    source.thenApplyAsync(value -> value * 2, cpuExecutor);
```

Using the Executor overload gives control over execution placement. Omitting the executor usually routes async stages to the common ForkJoinPool per the API's default async facility rule.

Async does not guarantee running in parallel with every other stage. If the executor has one worker, continuations still run sequentially. If the executor is busy or backed up, tasks wait.

### 4.3. thenCompose

thenCompose chains a step whose mapping function returns another CompletionStage:

```java
CompletableFuture<Payment> payment =
    order.thenCompose(this::authorizeAsync);
```

It expresses a dependency: authorization is created only from the order result. It does not guarantee authorize runs on its own thread; that depends on authorizeAsync's implementation and internal executor.

### 4.4. thenCombine

thenCombine merges two independent stages once both complete:

```java
CompletableFuture<Result> result =
    priceFuture.thenCombine(riskFuture, Result::new);
```

priceFuture and riskFuture can be launched independently. If submitted to an executor with enough workers, they have a chance to execute concurrently. thenCombine allocates no extra resources to make that happen.

### 4.5. allOf

CompletableFuture.allOf awaits completion of all supplied futures. It returns `CompletableFuture<Void>`; it does not collect typed results into a list automatically. Callers keep references to individual futures and read results after allOf completes.

If any future fails, allOf completes exceptionally once relevant futures finish; explicit graph-level error handling must be defined.

## 5. Java Streams: parallel() Is Not a Speedup Guarantee

The Stream API expresses pipelines over collections or data sources:

```java
long total = values.stream()
    .filter(value -> value > 0)
    .mapToLong(Integer::longValue)
    .sum();
```

You can request parallel execution:

```java
long total = values.parallelStream()
    .filter(value -> value > 0)
    .mapToLong(Integer::longValue)
    .sum();
```

parallelStream() marks the stream parallel. The runtime can split the source into chunks processed across multiple tasks. Effectiveness depends on splittability, data size, per-element cost, pool contention, and combining overhead.

### 5.1. Spliterator and Source Splitting

Parallel streams need to divide sources into independent chunks. ArrayList or arrays typically split better than sequential or hard-to-split I/O streams.

If a source splits poorly, one task may do nearly all the work while other workers sit idle. Parallel mode yields no effective parallelism if data cannot split.

### 5.2. Splitting and Merging Costs

Parallel streams incur overhead:

- Creating tasks and splitting inputs.
- Coordinating workers.
- Merging partial results.
- Synchronizing stateful or ordered operations.
- Object allocation and garbage collection.

For small lists or trivial calculations, overhead can exceed gains. For heavy, evenly splittable computations, parallel streams can help.

### 5.3. Encounter Order

Some operations preserve encounter order per stream contracts. forEach may execute in any order on parallel streams; forEachOrdered preserves encounter order at the cost of reduced output parallelism.

Never mutate shared collections via side effects inside forEach without proper synchronization:

```java
var output = new java.util.ArrayList<Integer>();
values.parallelStream().forEach(output::add); // Unsafe
```

Prefer collectors with proper combining semantics:

```java
List<Integer> output = values.parallelStream()
    .filter(value -> value > 0)
    .toList();
```

### 5.4. Blocking I/O in Parallel Streams

Parallel streams fit pure CPU-bound transformations better. Running blocking HTTP/database calls on the common pool ties up workers and degrades unrelated tasks sharing the pool.

For I/O needing concurrency limits, timeouts, and backpressure, use dedicated executors or appropriate reactive/client APIs.

## 6. Flow and Reactive Streams: Demand Is Not Parallelism

The Java Flow API provides:

- Publisher emits items.
- Subscriber receives items.
- Subscription allows requesting item counts and cancelling.
- Processor acts as both Subscriber and Publisher.

Flow defines a protocol compatible with Reactive Streams; JDK Flow itself does not bundle a full map/flatMap/scheduler operator suite like reactive libraries.

### 6.1. request(n) and Backpressure

Subscribers declare capacity via request(n). Publishers must respect demand per protocol. This regulates flow and prevents overwhelming consumers.

Demand does not dictate that $n$ items be processed simultaneously. A publisher can emit sequentially; implementations or libraries choose concurrency separately.

### 6.2. Threading Is an Implementation Choice

The Flow protocol does not mandate a separate thread per operator or parallel processing of items. Publishers, Processors, or libraries built on Flow decide dispatching and scheduling.

Always read the chosen implementation's documentation to know:

- Which threads run callbacks.
- Whether concurrent onNext calls can occur on one subscription.
- Which operators switch execution contexts.
- What flatMap/merge concurrency defaults to.
- How retries/resubscriptions affect effect counts.

### 6.3. Reactive Operators and Side Effects

Map/filter operators usually represent transformations. Operators like flatMap may subscribe to inner publishers and overlap inner operations depending on the library. concatMap usually preserves order by processing inner publishers sequentially.

Never infer concurrency merely from operator names. Check exact semantics and concurrency configuration of the library in use.

### 6.4. Backpressure and Retries Solve Different Problems

- Backpressure regulates producer rate to downstream demand.
- Retries re-run failed operations per policy.

Unbounded retries cause retry storms, slowing downstream further. Enforce retry budgets, backoff, jitter, timeouts, and concurrency limits.

## 7. What Dataflow Does Not Guarantee Automatically

| What the graph shows | What cannot be inferred automatically |
| --- | --- |
| B depends on A's output | A and B run on two separate threads |
| Two branches lack direct dependency | Both branches definitely run concurrently |
| Many nodes exist | Many cores or workers exist |
| Edge between two operators | Edge is a network connection |
| Many records arrive | Each record runs in parallel |
| Async stage exists | Stage always runs on a separate thread |
| Parallel mode enabled | Throughput scales linearly with workers |
| Backpressure exists | Downstream automatically gains capacity |
| Retry configured | Side effects execute only once |
| Multiple workers active | Global output preserves input order |

These distinctions are vital when architecting Java systems: graphs describe dependencies; APIs define contracts; executors/schedulers allocate resources and schedule execution; applications must manage state, ordering, and effects.

## 8. Ordering, Determinism, and State Safety

Two independent branches can complete in any order. That is fine if outputs combine via order-independent semantics. When business rules require order, specify it explicitly.

### 8.1. Per-Key Ordering

If events for the same account must run in order, partition by accountId and process sequentially within partitions. Different accounts can still proceed concurrently.

### 8.2. Global Ordering

Preserving global order generally requires a single sequencing point or a merge step restoring order by sequence number. This can limit throughput because later outputs wait on earlier items.

### 8.3. Pure Computations Parallelize More Easily

When nodes compute solely from immutable inputs without modifying shared state, branches run independently with minimal synchronization. When nodes mutate globals, mutable collections, or external services, concurrency demands additional contracts.

### 8.4. Race Conditions

Example of two tasks updating a sum:

```java
total += amount; // Not atomic across concurrent threads
```

Updates can be lost. Solutions:

- Compute partial totals per task and merge afterward.
- Partition state so one owner performs updates.
- Use atomics/locks when semantics fit.
- Use database transactions or compare-and-set for external state.

Concurrent collections do not make multi-step business sequences atomic on their own.

### 8.5. Side Effects and Retries

Runtimes may retry tasks or resubscribe on errors. Nodes sending payments or writing databases may execute multiple times. Use idempotency keys, deduplication, transactions, or outboxes per sink contract.

Never treat graph dependencies as an exactly-once guarantee. Observable exactly-once effects require coordinating source position, state, and sink commits.

## 9. Measuring Actual Parallelism

Do not judge parallelism by node counts or future counts. Measure:

| Metric | Question |
| --- | --- |
| Active worker/thread count | How many workers are genuinely busy? |
| CPU utilization | Is CPU utilized or waiting on I/O? |
| Task queue depth | How many ready tasks have not started? |
| Queue wait time | How long do tasks wait in the executor before starting? |
| Task duration | How long does each branch take? |
| Wall-clock duration | How long does the full graph take? |
| Throughput | How many records/second? |
| p95/p99 latency | How does tail latency shift? |
| Backpressured time | How long are nodes blocked by downstream? |
| Allocation/GC | Does parallelism increase allocation and GC? |
| Network bytes | What is inter-worker transfer cost? |

### 9.1. Speedup and Efficiency

Let $T_1$ be sequential runtime and $T_p$ be runtime with $p$ workers:

\[
Speedup(p)=\frac{T_1}{T_p}
\]

\[
Efficiency(p)=\frac{Speedup(p)}{p}
\]

For example, $T_1 = 100$ seconds, $T_4 = 35$ seconds:

\[
Speedup(4)=\frac{100}{35}\approx2.86
\]

\[
Efficiency(4)\approx0.714
\]

Efficiency is roughly 71.4%. The remainder stems from sequential work, scheduling, imbalance, and overhead.

### 9.2. Amdahl's Law

If the parallelizable fraction of work is $s$ and the sequential fraction is $1-s$, ideal speedup with $p$ workers is bounded by:

\[
Speedup(p)=\frac{1}{(1-s)+\frac{s}{p}}
\]

If only 80% of work can parallelize, even with vast worker counts the 20% sequential fraction caps ideal speedup at 5x. In practice, real overhead reduces it further.

### 9.3. Benchmarking Properly

- Use identical inputs and semantics when comparing sequential vs. parallel.
- Warm up the JVM before measuring.
- Run multiple iterations and examine median, p95/p99.
- Separate CPU-bound from blocking I/O.
- Include graph creation, queue wait, and merge time.
- Check whether sources split cleanly and whether data is skewed.
- Avoid heavy synchronous logging inside measured regions.
- Verify output and side-effect equivalence, not throughput alone.

## 10. Java 17: Building a DAG with CompletableFuture

The following example has two independent branches after normalization:

- Branch A computes an adjusted value.
- Branch B computes a risk score.
- Both branches submit to a two-worker CPU executor.
- join combines results.
- Sink runs on an I/O executor.

The graph describes dependencies; executors provide concurrent execution capacity for branches.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public class DataflowSchedulingDemo {
    record Input(int value) {}
    record Normalized(int value) {}
    record Result(int adjustedValue, int riskScore) {}

    static ExecutorService namedPool(String prefix, int size) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task ->
            new Thread(task, prefix + "-" + sequence.incrementAndGet());
        return Executors.newFixedThreadPool(size, factory);
    }

    static void pause(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new CompletionException(exception);
        }
    }

    static Normalized normalize(Input input) {
        System.out.println("normalize on " + Thread.currentThread().getName());
        return new Normalized(Math.max(0, input.value()));
    }

    static int calculatePrice(Normalized input) {
        System.out.println("price branch on " + Thread.currentThread().getName());
        pause(300);
        return input.value() * 3;
    }

    static int calculateRisk(Normalized input) {
        System.out.println("risk branch on " + Thread.currentThread().getName());
        pause(300);
        return input.value() > 50 ? 80 : 20;
    }

    static Result combine(int price, int risk) {
        System.out.println("join on " + Thread.currentThread().getName());
        return new Result(price, risk);
    }

    static void writeResult(Result result) {
        System.out.println(
            "sink on " + Thread.currentThread().getName() + ": " + result
        );
    }

    public static void main(String[] args) {
        ExecutorService cpuPool = namedPool("cpu", 2);
        ExecutorService ioPool = namedPool("io", 2);

        try {
            CompletableFuture<Normalized> normalized =
                CompletableFuture
                    .supplyAsync(() -> new Input(42), ioPool)
                    // Non-async continuation may run on the completing thread.
                    .thenApply(DataflowSchedulingDemo::normalize);

            CompletableFuture<Integer> price =
                normalized.thenApplyAsync(
                    DataflowSchedulingDemo::calculatePrice,
                    cpuPool
                );

            CompletableFuture<Integer> risk =
                normalized.thenApplyAsync(
                    DataflowSchedulingDemo::calculateRisk,
                    cpuPool
                );

            CompletableFuture<Result> joined =
                price.thenCombine(risk, DataflowSchedulingDemo::combine);

            joined.thenAcceptAsync(
                DataflowSchedulingDemo::writeResult,
                ioPool
            ).join();
        } finally {
            cpuPool.shutdown();
            ioPool.shutdown();
        }
    }
}
```

Run with JDK 17 or later:

```bash
javac DataflowSchedulingDemo.java
java DataflowSchedulingDemo
```

A single run may print thread names similar to:

```text
normalize on io-1
price branch on cpu-1
risk branch on cpu-2
join on cpu-2
sink on io-1: Result[adjustedValue=126, riskScore=20]
```

Log order between the two branches can vary. With a two-worker executor, both branches can run concurrently; exact timing is not guaranteed because the scheduler and OS decide CPU allocation. Replacing cpuPool with a single-thread executor keeps both branches logically independent while running them sequentially on that executor.

### 10.1. What This Example Proves

- normalized is a shared dependency for both branches.
- price and risk do not depend on each other and can be submitted independently.
- thenCombine waits for both results before constructing Result.
- Executors define which worker pools execute async stages.
- thenApply does not spawn its own thread.
- The result does not depend on branch completion order because combine receives both values.

### 10.2. What This Example Does Not Guarantee

- Does not guarantee both branches start in the exact same nanosecond.
- Does not guarantee an exact 2x speedup.
- Does not provision two physical CPUs or two machines.
- Provides no backpressure for an unbounded record source.
- Provides no retries, checkpoints, or exactly-once sink.
- Does not prove blocking I/O is safe merely by using CompletableFuture.

## 11. Choosing Java APIs by Requirement

| Requirement | Typical suitable tool | What you must manage manually |
| --- | --- | --- |
| Synchronous collection transforms | Stream | Pure functions, cost, and ordering |
| Splitting CPU work over collections | Parallel Stream | Source split, common pool, merge, and side effects |
| Chaining async stages | CompletableFuture | Executors, exceptions, timeouts, and cancellation |
| Combining independent stages | thenCombine / allOf | Resource limits and error aggregation |
| Streams with demand/backpressure | Flow or Reactive Streams libraries | Schedulers, operator concurrency, retries, and lifecycle |
| Distributed/stateful pipelines | Stream processing/dataflow runtime | Partitioning, checkpoints, state, network, and recovery |

Never pick an API solely because its name contains parallel or async. Choose by required semantics: data source, splittability, backpressure, ordering, state, failure handling, and executor deployment.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing two branches in a graph and assuming two threads | Wrong latency expectations | Check executors and active workers |
| Using thenApply and assuming async execution | Blocking continuation ties up upstream completing thread | Use thenApplyAsync with an appropriate executor when needed |
| Using thenApplyAsync without managing executors | Mixed workloads contend on common pool | Pass dedicated executors |
| Using a single-thread executor expecting parallelism | Tasks queue up sequentially | Provision suitable workers and measure capacity |
| Calling parallelStream on tiny lists | Overhead outweighs benefits | Benchmark sequential and parallel |
| Using parallelStream with blocking I/O | Common pool workers tied up | Use bounded I/O executors/clients |
| Modifying shared ArrayList in parallel forEach | Race conditions or corrupted data | Use collectors or partial results then merge |
| Assuming Flow automatically runs multi-threaded | Wrong scheduling expectations | Read Publisher/library contracts |
| Confusing backpressure with parallelism | Raises demand without adding compute capacity | Measure workers and downstream throughput |
| Confusing retry with exactly-once | Side effects may duplicate | Idempotency, transactions, or deduplication |
| Ignoring ordering | Output may arrive out of order | Per-key ordering or sequence numbers |
| Spawning unbounded tasks | Queues and memory grow | Bounded queues, admission control, and backpressure |
| Timing wall-clock once | Results skewed by JIT/GC/scheduler | Warm up and benchmark multiple times |

## 13. Workflow for Evaluating Parallelism

1. **Draw the dependency graph:** identify nodes, edges, fan-out, joins, and feedback.
2. **Identify independent nodes:** find branches lacking direct dependencies.
3. **Assess data splittability:** does the source partition/split cleanly?
4. **Classify work types:** CPU-bound, blocking I/O, or network-bound.
5. **Select executors/schedulers:** separate CPU and blocking I/O where appropriate.
6. **Set resource bounds:** worker counts, queues, connections, memory, and quotas.
7. **Define ordering/state:** per-key, global, or unordered.
8. **Audit side effects:** are retries safe, is idempotency enforced?
9. **Measure sequential baseline:** record throughput, latency, and resource utilization.
10. **Increase parallelism incrementally:** monitor queue wait, active workers, CPU, backpressure, and GC.
11. **Compare speedup/efficiency:** find where overhead overtakes gains.
12. **Test failures and overload:** confirm concurrency never breaks correctness or creates unbounded queues.

## 14. Practice Exercises

### Exercise 1: Reading Dependency Graphs

A graph has A -> B, B -> C, and B -> D; both C and D connect into E.

1. Which nodes can become ready after B?
2. Which nodes must E wait for?
3. Why can't you conclude C and D run on two threads?

### Exercise 2: Concurrency or Parallelism?

One thread manages two futures. The first waits for an HTTP response; while waiting, the thread processes the second future.

1. Is this concurrency or parallelism?
2. When can two CPU computations genuinely run in parallel?
3. Can a single-threaded executor deliver parallel execution?

### Exercise 3: CompletableFuture Continuations

A stage uses thenApply to parse payloads; the prior stage completed on an I/O thread.

1. Must thenApply spawn a new thread?
2. What happens if parsing is CPU-heavy and blocking?
3. Which API selects a CPU executor?

### Exercise 4: thenCombine

Two independent futures are created via supplyAsync on a fixed thread pool with two workers.

1. Why can they execute concurrently?
2. What happens if the pool has only one worker?
3. Does thenCombine allocate extra workers on its own?

### Exercise 5: Parallel Streams

A parallel stream processes 100 elements, each adding a small integer.

1. Why can parallel be slower than sequential?
2. Which source property is needed for efficient splitting?
3. Why shouldn't a shared ArrayList be mutated inside forEach?

### Exercise 6: Flow and Backpressure

A subscriber calls request(100), yet the implementation processes one item at a time.

1. Does demand 100 mean 100 items must run in parallel?
2. What determines threading/concurrency?
3. Which problem does backpressure solve?

### Exercise 7: Measuring Speedup

Sequential time is 120 seconds, and parallel time across 4 workers is 50 seconds.

1. Calculate speedup.
2. Calculate efficiency.
3. Name three reasons speedup is below 4x.

### Exercise 8: Side Effects

Two independent branches both invoke a payment API for an order due to graph retries.

1. Does the dependency graph prevent duplicate payments?
2. Which mechanism is needed?
3. Why must parallelism and retries be designed alongside idempotency?

### Reference Answers

- **Exercise 1:** C and D can become ready after B. E must wait for both C and D. They merely have the opportunity to run concurrently; executors and resources determine actual execution.
- **Exercise 2:** This is concurrency because both tasks overlap in progress. CPU computations run in parallel when multiple workers/cores are available and the scheduler dispatches them simultaneously. A single-thread executor cannot execute two CPU tasks simultaneously.
- **Exercise 3:** thenApply does not have to spawn a new thread; continuations may run on the thread completing the prior stage or the registering thread if already complete. Heavy parsing can tie up the I/O thread. Use thenApplyAsync with a CPU executor.
- **Exercise 4:** Both tasks can be picked up and run simultaneously by the two workers. A single-worker pool queues and runs them one after another. thenCombine only combines results without creating workers.
- **Exercise 5:** Task splitting, coordination, and merge costs exceed tiny additions. The source needs a Spliterator supporting clean, balanced splits. Shared ArrayList is not thread-safe for concurrent adds; use an appropriate collector.
- **Exercise 6:** No. `request(100)` is demand, not concurrency degree. The publisher/library and scheduler decide dispatch. Backpressure throttles item volume so consumers are not overwhelmed.
- **Exercise 7:** Speedup = $120/50 = 2.4$. Efficiency = $2.4/4 = 0.6$ (60%). Causes: sequential portions, task imbalance, scheduling/merge overhead, poorly splittable sources, CPU quotas, or blocking.
- **Exercise 8:** No. Graphs only describe dependencies; retries can re-run effects. Use stable idempotency keys tied to order/business intent, transactions, or deduplication. Parallelism lets attempts overlap, requiring atomic idempotency at effect boundaries.

## Summary

A dataflow graph describes dependencies and how data moves between nodes. Independent nodes can become ready together, yet schedulers, executors, and resources determine when, where, and whether they truly execute in parallel. Concurrency is overlapping progress; parallelism is simultaneous execution; distributed execution adds network transport and inter-process failures. In Java, thenApply creates no new thread, thenApplyAsync uses the default executor or a specified one, and thenCombine merely combines independent stages. Parallel Streams incur split/merge overhead and depend on the source; Flow/Reactive Streams govern demand/backpressure without mandating parallel scheduling. To confirm benefits, measure active workers, queue wait, throughput, latency, CPU, backpressure, and speedup—while keeping ordering, state, and side effects safe so concurrency never alters correctness.
