# Limitations of Streams Compared to General-Purpose Graph Executors

Java Streams are a convenient API for describing a sequential chain of data transformations: pull elements from a source, filter, map, group, or aggregate, and produce a result at a terminal operation. This model fits collection processing and many in-process batch pipelines very well.

However, a Stream pipeline is not a general-purpose dataflow graph. Streams provide no public model for declaring multiple dependent branches, merging results from asynchronously executing branches, scheduling individual nodes, throttling between producers and consumers, persisting state/checkpoints, or recovering a distributed graph. Parallel Streams can divide a traversal into multiple tasks, yet they do not turn the Stream API into a graph orchestrator.

What matters is choosing the right abstraction. Use Streams when the job is primarily a finite traversal expressible as a chain of transformations and a terminal operation. When a computation involves fan-out/fan-in, asynchronous dependencies, long-lived state, backpressure, retries, or recovery, a different execution model is required, such as CompletableFuture, Flow/Reactive Streams, or a stream-processing engine.

This lesson belongs to the **Dataflow in Java** chapter of the DATAFLOW_PROGRAMMING module. It focuses on the boundaries of the Stream API, why Parallel Streams do not solve all dataflow problems, and how to select the right Java tool for the computation's structure.

## 1. Which Problems Do Java Streams Solve?

The Stream API describes how to process a sequence of elements using operations such as:
- filter to drop elements failing a condition.
- map to transform an element into another value.
- flatMap to map an element into zero, one, or many elements and flatten them.
- sorted, distinct, limit, and skip to apply stateful or bounding transformations.
- collect, reduce, count, min, max, and forEach to terminate the pipeline.

For example, a revenue report can filter paid orders, extract amounts, and sum by region:

~~~java
Map<String, BigDecimal> revenueByRegion = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.mapping(
                        Order::total,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                BigDecimal::add
                        )
                )
        ));
~~~

This is declarative: readers see the transformations and desired outcome without writing loops, counters, or accumulators manually.

The Stream API fits when:
- The data source is finite and traversable.
- Each element passes through a sequence of transformations.
- The final result can be expressed by a single terminal operation.
- Required state resides primarily inside collectors or individual operations.
- There is no need to orchestrate independent nodes with separate lifecycles.

## 2. Execution Model of a Stream Pipeline

A Stream pipeline typically has three parts:

~~~mermaid
flowchart LR
    S["Source"] --> I1["Intermediate operation"]
    I1 --> I2["Intermediate operation"]
    I2 --> I3["Intermediate operation"]
    I3 --> T["Terminal operation"]
    T --> R["Result"]
~~~

- **Source:** collection, array, generator, file lines, or another source.
- **Intermediate operations:** create a new pipeline, usually lazy and not processing data immediately.
- **Terminal operation:** triggers traversal and produces a result or side effect.

Example:

~~~java
List<String> names = users.stream()
        .filter(User::active)
        .map(User::displayName)
        .map(String::trim)
        .toList();
~~~

The filter and map steps typically execute only when the terminal operation toList is invoked. The runtime can fuse multiple steps to avoid allocating intermediate collections for each transformation.

Laziness lets Streams push each element through multiple steps without materializing full intermediate results after every operator. Yet lazy evaluation does not mean the runtime is building a DAG capable of scheduling individual nodes independently. The API only provides pipeline traversal with semantics defined by the Stream contract.

## 3. Streams Are Single-Use Pipelines

A Stream object can only be consumed once. After a terminal operation, the same object cannot be used again.

~~~java
Stream<String> pipeline = names.stream()
        .filter(name -> !name.isBlank());

List<String> selected = pipeline.toList();

// Cannot call pipeline.count() after it has been consumed.
~~~

If another traversal is needed, create a new Stream from a re-traversable source:

~~~java
long count = names.stream().filter(String::isBlank).count();
List<String> cleaned = names.stream()
        .filter(name -> !name.isBlank())
        .map(String::trim)
        .toList();
~~~

These two pipelines read the source twice and evaluate separate conditions. For in-memory collections, this is often acceptable. For large files, database cursors, or single-read network sources, opening two pipelines can waste I/O, yield inconsistent snapshots, or be impossible.

A general-purpose dataflow graph can represent an upstream node shared across multiple consumers. Stream objects provide no such graph identity or fan-out mechanism. To share data, the application must explicitly materialize results, use a suitable collector, or choose a different abstraction.

## 4. Transformation Chains Are Not General Dependency Graphs

In a Stream pipeline, intermediate operations are chained linearly. A map produces a value for the next step; filter decides whether an element proceeds; the terminal operation consumes the pipeline.

A general-purpose dataflow graph can express richer relationships:

~~~mermaid
flowchart TD
    S["Order source"] --> N["Normalize"]
    N --> P["Calculate price"]
    N --> T["Calculate tax"]
    P --> J["Combine"]
    T --> J
    J --> O["Invoice output"]
~~~

Here, Normalize is a shared dependency for two branches. Calculate price and Calculate tax can run independently after Normalize completes. Combine only runs once both results are ready.

Some cases can be simulated by traversing a Stream multiple times or collecting into a collection and processing each branch. However, that is orchestration logic organized manually by the application. The Stream API does not provide addressable graph nodes, dependency edges, fan-out/fan-in schedulers, or graph rewrites.

## 5. Fan-Out: One Input Going to Multiple Branches

Fan-out occurs when the same input feeds multiple independent computations. For instance, an order must generate an invoice, update statistics, and run a risk check.

Streams can produce multiple results from a single pass by collecting into a composite result structure. Java's teeing collector can send the same stream of elements to two downstream collectors and combine their final results. Still, this is a predefined collector combinator, not a general graph runtime supporting arbitrary branches and dependencies.

Writing two separate pipelines over the same collection may traverse the source twice. Materializing an intermediate list to split branches incurs memory, allocation, and snapshot creation costs. If the source is an infinite stream or single-read source, this strategy requires a different design altogether.

An important decision is whether branches must observe the exact same data snapshot. Sharing a mutable collection across parallel branches can create race conditions or cause branches to observe inconsistent states.

## 6. Fan-In: Merging Results from Multiple Branches

Fan-in occurs when a downstream step requires results from multiple dependencies. For instance, an invoice total needs subtotal and tax; issuing the invoice must wait until both are ready.

Streams can compute multiple aggregates inside one collector or gather data and then perform a combining step. However, the API has no general primitive equivalent to a node awaiting multiple futures and combining them according to a dependency graph.

Fan-in questions that must be resolved:
- Must all branches be awaited or can partial results be emitted?
- If one branch fails, is the other cancelled?
- Which branches can run in parallel?
- Must results preserve input order or completion order?
- Are there timeouts for slow dependencies?
- Can the failed branch be retried individually or must the entire computation rerun?

A Stream reduce solves combining elements within one traversal. It does not replace a coordinator for independent computations with separate completion times, failures, and lifecycles.

## 7. Stateful Operations Do Not Equal a Stateful Dataflow Runtime

Streams have operations that require state during traversal:
- distinct tracks elements already seen.
- sorted typically buffers data to sort.
- limit and skip track processed element counts.
- groupingBy and reduction maintain accumulators during the terminal operation.

This is state scoped to a single pipeline execution. The Stream API does not automatically provide durable keyed state stores, state TTLs, checkpoints, snapshot/restore, or state management across multiple runs.

For example, distinct keeps seen values during the current traversal. It is not a deduplication store recoverable across process restarts for events arriving over multiple days. Achieving those semantics requires persistence and recovery protocols or a stream-processing framework.

## 8. Parallel Streams Are Not General-Purpose Schedulers

Calling parallelStream or parallel on a Stream lets the runtime split source traversal into chunks and process those chunks concurrently when the source supports splitting.

~~~java
long total = orders.parallelStream()
        .filter(Order::isPaid)
        .mapToLong(Order::itemCount)
        .sum();
~~~

Parallel Streams are useful when:
- The source splits into relatively balanced partitions.
- Per-element computation is sufficiently independent.
- Processing cost outweighs task-splitting and result-merging overhead.
- Collectors/reductions have semantics compatible with parallel execution.

However, parallelStream does not provide:
- A public per-node scheduler for a graph.
- Arbitrary dependency graphs between computations.
- Placement policies assigning nodes to specific executors or hosts.
- Dedicated per-edge queues and capacity management.
- Per-node orchestration of retries, checkpoints, and recovery.
- Backpressure control between asynchronous producers and consumers.

Parallel Streams parallelize the execution of a single pipeline traversal. They are not a general-purpose orchestration system.

## 9. Scheduler and Executor Limitations

Parallel Streams typically use the JVM's shared ForkJoinPool for default parallel tasks. Applications have no standard API on Stream objects to assign dedicated executors per operator, set priorities, cap concurrency per node, or pin computations to specific workers.

This causes friction when a pipeline mixes different kinds of work:
- CPU-bound transformations needing multiple cores.
- Blocking I/O waiting on databases or HTTP.
- Tasks with differing SLAs.
- Multiple tenants needing isolated quotas.
- A heavy branch starving other tasks sharing the pool.

Putting blocking I/O into a parallel stream can tie up workers while waiting and degrade throughput for other work sharing the pool. When you need control over executors, concurrency, timeouts, and isolation, express the work using CompletableFuture/Executor or a runtime with an explicit scheduler.

## 10. No General Asynchronous Dependency Scheduling

A dataflow graph can declare that node C depends on A and B. Once A and B finish, C is triggered. If A fails, the runtime can apply a separate retry policy while B continues or is cancelled depending on semantics.

Streams execute mainly by having a terminal operation pull data through the pipeline. They do not offer a future-dependency model for independent nodes.

For example, three steps may have distinct relationships:
- Reading customer details and reading pricing tables can run concurrently.
- Calculating a quote requires both results.
- Persisting the quote must only run after the calculation succeeds.

With Streams, an application usually has to orchestrate the I/O beforehand, await the results, and only then build the pipeline. That works for a small workflow, but as graphs grow in branches and dependencies, manual orchestration dominates the application code.

## 11. No Backpressure Contract for Asynchronous Flows

Backpressure is the mechanism by which a consumer signals to a producer how many elements it is ready to receive. This matters when data emission rates can exceed processing speeds.

The Stream API uses a traversal model driven by the terminal operation, generally suited for finite sources and synchronous per-pass processing. It does not define an asynchronous demand protocol like Reactive Streams:
- The consumer requests a number of elements.
- The publisher emits only according to received demand.
- The consumer requests more once finished processing.
- The runtime bounds buffered data in flight.

A Stream pipeline provides no queue capacity, request(n), overflow policy, or rate-coordination protocol across asynchronous stages. A terminal operation consuming data does not replace a backpressure protocol between independent components.

When reading a large source, a Stream backed by a file or iterator enables pull-style processing without loading the whole dataset into memory. However, if producer and consumer run asynchronously at independent speeds with a queue between them, an abstraction supporting explicit flow control is required.

## 12. Infinite Streams and Subscription Lifecycles

Streams can represent infinite sources using generate or iterate. Example:

~~~java
Stream<Long> sequence = Stream.iterate(0L, n -> n + 1);
List<Long> firstTen = sequence.limit(10).toList();
~~~

limit makes this traversal finish after ten elements. Yet the Stream API does not define a long-lived subscription with demand, cancellation signals, reconnects, retry policies, or lifecycles between a producer and multiple subscribers.

An infinite stream without a naturally terminating operation will keep consuming until an external stop condition or short-circuit ends traversal. Lifecycle control remains the caller's responsibility.

For long-lived event feeds, you must answer:
- Who owns the subscription?
- When the consumer slows down, must the producer pause or buffer?
- When a client disconnects, is upstream work cancelled?
- On process restart, where does reading resume?
- Are there multiple independent subscribers or a shared broadcast?
- When the source fails, from which cursor does it reconnect?

These are responsibilities of a streaming runtime or application coordinator, outside the Stream API.

## 13. No Cycles or Feedback Loops in Standard Pipelines

A DAG is directed and acyclic; each node runs once its dependencies are ready. Some general dataflow systems also support feedback loops or iterative computations with explicit termination rules.

Standard Stream pipelines are one-way transformation chains. They have no primitives to wire a stage's output back into an earlier stage's input, manage multi-round loops, retain state across iterations, or detect convergence.

An outer Java loop can iterate across fresh Streams, but then the application manually manages:
- Convergence conditions.
- Previous iteration state.
- Iteration limits.
- Detecting non-converging cycles.
- Checkpointing between rounds.
- Failure handling and resumption.

For iterative graph algorithms, feedback computations, or cyclic dataflows, use a runtime built for that model or an explicit loop algorithm with application-controlled state lifecycles.

## 14. Exceptions, Retries, and Per-Branch Failures

In Streams, unchecked exceptions thrown from the source, intermediate operations, or terminal operation typically escape the terminal operation and fail the entire traversal. The API provides no per-edge error channels or per-node retry policies.

An application can catch exceptions inside a lambda, convert them to error results, or log them. However, that is application-defined business logic. Be cautious when catching errors and returning null or skipping elements, as that can silently turn data errors into missing results.

A graph runtime may need to:
- Retry node A without re-running node B which already succeeded.
- Route failed records to a dead-letter queue.
- Preserve per-partition ordering when an event fails.
- Time out a dependency.
- Cancel dependent branches when a computation is no longer needed.
- Persist errors in checkpoints to resume processing.

Streams do not orchestrate these policies automatically. Retrying a terminal operation by re-running the entire pipeline can repeat prior computations and side effects.

## 15. Resource Lifecycle and Cancellation

A Stream may hold resources such as files or channels. For AutoCloseable sources, use try-with-resources to ensure timely closing:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    long errors = lines.filter(line -> line.contains("ERROR")).count();
}
~~~

This manages resources for a single traversal. It is not a lifecycle manager for a graph with multiple nodes, queues, subscriptions, and workers.

A graph runtime must determine:
- When a node finishes, which resources are released?
- When a branch is cancelled, does a shared upstream branch still have other consumers?
- When a job stops, are queues drained or cancelled immediately?
- Are in-flight requests awaited, cancelled, or left to time out?
- Upon restart, which resources and state are restored?

Streams have short-circuit operations like findFirst, anyMatch, or limit to halt traversal early in some situations. However, they do not provide structured cancellation across a whole computation graph or guarantee aborting an in-flight HTTP request inside a lambda.

## 16. Spliterator: Source Splitting Mechanism, Not a Graph Scheduler

Parallel Streams rely heavily on Spliterator's ability to split a source. A Spliterator provides:
- tryAdvance to pass the next element to a consumer.
- forEachRemaining to traverse remaining elements.
- trySplit to split off a chunk of data into another Spliterator.
- characteristics to describe properties such as ORDERED, SIZED, SUBSIZED, IMMUTABLE, or DISTINCT.

A source that splits evenly generally makes parallel execution more effective. ArrayList splits well by index ranges; an I/O or iterator source may split poorly and fail to achieve similar speedups.

Spliterator solves traversal partitioning. It does not express dependencies between independent computations, create edge queues, schedule nodes by topology, or provide graph checkpoints. It is an internal parallel-traversal mechanism of Stream implementations.

## 17. Parallel Reduction Requires Valid Combining Operations

When processing in parallel, the runtime computes partial aggregates across chunks and then combines them. The combining operation must satisfy identity and associativity requirements under the reduction/collector contract.

For instance, integer addition without overflow can group chunks and sum subtotals. Conversely, string concatenation, updating a shared ArrayList, or unsafe operations on mutable objects can cause race conditions or wrong results.

Guidelines:
- Prefer reduce and collectors designed for parallel execution.
- Never use unsynchronized shared mutable accumulators.
- Do not assume parallel stream processing order matches source order.
- Only use unordered when business semantics permit dropping encounter order.
- Measure task-splitting and combining overhead rather than assuming parallel is faster.

forEachOrdered preserves encounter order for terminal actions, yet does not turn the whole pipeline into a globally ordered or checkpointed graph. It can reduce parallelism at the output emission step.

## 18. Side Effects in Streams Are Not Effect Orchestration

Stream behavioral parameters should be non-interfering with the source and avoid stateful side effects. Writing to shared variables inside map or filter can introduce race conditions when running in parallel.

peek is helpful for debugging pipeline flows, but should not be used for mandatory side effects. Stream implementations may optimize pipelines and are not required to execute behavioral parameters if doing so does not affect the terminal operation's result under the contract.

If a mandatory operation such as audit logging or publishing a message is required, place it at an explicit boundary and define retries/idempotency. Do not rely on peek to guarantee execution.

## 19. Sharing One Traversal with the teeing Collector

Not every fan-out requires a graph runtime. If a single collection traversal needs to compute a fixed set of aggregates, Collectors.teeing can feed each element to two collectors and combine their results.

~~~java
record PaidOrderStats(long count, BigDecimal revenue) {}

PaidOrderStats stats = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Order::total,
                        BigDecimal::add
                ),
                PaidOrderStats::new
        ));
~~~

This example traverses paid orders once to compute both count and revenue. It is preferable to building two separate pipelines when both aggregates can be computed by a single terminal collector.

However, teeing remains a predefined collector combinator. It does not create stages with separate executors, give branches independent retry/cancellation policies, emit independent output streams, or support arbitrary dynamic graphs.

Likewise, flatMap is not multicast. flatMap turns an element into a sub-stream and merges those elements into the same downstream pipeline; it does not send the same element to multiple independent consumers.

## 20. CompletableFuture Fits Finite Dependency Graphs

CompletableFuture represents an asynchronous result that completes in the future. Stages such as thenApply, thenCompose, thenCombine, and allOf allow declaring dependencies between computations.

~~~mermaid
flowchart TD
    O["Load order"] --> P["Calculate subtotal"]
    O --> T["Calculate tax"]
    P --> J["Combine invoice"]
    T --> J
    J --> S["Save invoice"]
~~~

This model is much closer to a DAG than Streams:
- One future can serve as a shared dependency for multiple stages.
- Independent branches can execute concurrently.
- thenCombine awaits two results to produce the next result.
- Executors can be specified for async stages.
- Exceptions can be handled with exceptionally, handle, or whenComplete.

CompletableFuture fits finite workflows, request/response flows, or small in-process dependency graphs. It does not inherently provide infinite streams, demand-based backpressure, durable state, checkpoints, replay, or multi-machine distributed execution.

## 21. Flow API and Reactive Streams for Asynchronous Streams

Java includes interfaces in java.util.concurrent.Flow: Publisher, Subscriber, Subscription, and Processor. They align with the Reactive Streams model and support demand via Subscription.request(n).

A consumer can request the number of elements it is ready to accept. The publisher must honor demand and emit data per the protocol. This provides the foundation for coordinating rates between asynchronous components.

However, Flow is a JDK set of interfaces and a protocol, not a rich operator suite or a full distributed graph engine. SubmissionPublisher offers a basic asynchronous publisher implementation in the JDK, whereas libraries like Reactor or RxJava provide extensive operators and runtimes.

When choosing Reactive Streams, you still must evaluate:
- Buffer sizes and overflow strategies.
- Error propagation and retry policies.
- Schedulers/executors and thread boundaries.
- Resource lifecycles and cancellation.
- Whether durability, replay, and checkpointing are built-in or must be integrated separately.

Backpressure solves demand between publisher and subscriber; it does not automatically deliver distributed recovery or an exactly-once sink.

## 22. Comparison Table of Java Abstractions

| Requirement | Stream API | CompletableFuture | Flow / Reactive Streams | Distributed stream engine |
|---|---|---|---|---|
| Processing finite collections | Very suitable | Possible, not primary purpose | Possible, often over-abstracted | Possible, usually for large workloads |
| map/filter/reduce chains | Built-in | Manually chained stages | Operators via implementations | Engine-provided operators |
| Fan-out/fan-in dependencies | Limited, mainly via collectors/materialization | Built-in for finite async results | Possible via library operators and graphs | Built-in |
| Selecting executors/schedulers | Limited with parallel streams | Explicit executor per async stage | Usually schedulers per implementation | Engine scheduler/parallelism |
| Asynchronous backpressure | No demand protocol | No | Per Reactive Streams protocol | Usually custom flow control |
| Long-lived infinite streams | Creatable/traversable, manual lifecycle | Unsuitable for unbounded element streams | Suitable | Suitable |
| Durable state/checkpoints | No | No built-in support | Depends on implementation and integration | Usually core capability |
| Replay/recovery | No | No built-in support | Depends on source/runtime | Often includes source offsets and checkpoints |
| Distributed across machines | No | No | No built-in support | Yes |
| Per-node/partition retries | Self-written | Handles future failures, no durable retry graph | Implementation-dependent | Runtime policies |

No single abstraction is best for every problem. Choose based on required semantics and acceptable operational cost.

## 23. Java 17 Example: Expressing Fan-Out and Fan-In with CompletableFuture

The example below loads an order, then computes subtotal and tax on two independent branches. When both results are ready, the Combine node builds the invoice and the Save node persists the result.

~~~mermaid
flowchart TD
    O["Load order"] --> P["Calculate subtotal"]
    O --> T["Calculate tax"]
    P --> J["Combine invoice"]
    T --> J
    J --> S["Save invoice"]
~~~

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowDagDemo {
    record Order(String id, BigDecimal subtotal) {}

    record Invoice(
            String orderId,
            BigDecimal subtotal,
            BigDecimal tax) {}

    static Order loadOrder(String id) {
        return new Order(id, new BigDecimal("100.00"));
    }

    static BigDecimal calculateTax(Order order) {
        return order.subtotal().multiply(new BigDecimal("0.10"));
    }

    static void saveInvoice(Invoice invoice) {
        System.out.println(
                "saved order=" + invoice.orderId()
                        + " subtotal=" + invoice.subtotal()
                        + " tax=" + invoice.tax()
        );
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try {
            CompletableFuture<Order> order =
                    CompletableFuture.supplyAsync(
                            () -> loadOrder("O-100"),
                            executor
                    );

            // Fan-out: two stages depend on the same order load result.
            CompletableFuture<BigDecimal> subtotal =
                    order.thenApplyAsync(Order::subtotal, executor);

            CompletableFuture<BigDecimal> tax =
                    order.thenApplyAsync(
                            DataflowDagDemo::calculateTax,
                            executor
                    );

            // Fan-in: build invoice only after both subtotal and tax complete.
            CompletableFuture<Invoice> invoice =
                    subtotal.thenCombineAsync(
                            tax,
                            (subtotalValue, taxValue) ->
                                    new Invoice(
                                            "O-100",
                                            subtotalValue,
                                            taxValue
                                    ),
                            executor
                    );

            CompletableFuture<Void> saved =
                    invoice.thenAcceptAsync(
                            DataflowDagDemo::saveInvoice,
                            executor
                    );

            saved.join();
        } catch (CompletionException error) {
            Throwable cause = error.getCause();
            System.err.println(
                    "Invoice workflow failed: " + cause
            );
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Save as **DataflowDagDemo.java**, compile with **javac DataflowDagDemo.java**, and run **java DataflowDagDemo** (Java 17 or later). With the sample data, output looks like:

~~~text
saved order=O-100 subtotal=100.00 tax=10.0000
~~~

How to read the graph:
- Load order is a shared dependency.
- Calculate subtotal and Calculate tax can run concurrently after order completes.
- Combine invoice awaits both branches.
- Save invoice runs only after the invoice is constructed.

CompletableFuture expresses dependencies more clearly than Streams, yet this example remains a finite workflow within a single JVM. join blocks the calling thread until completion. If the workflow handles millions of continuous events, demand/backpressure and durable state are needed. If the process crashes, CompletableFuture does not automatically persist the graph for recovery. If saveInvoice already wrote a side effect but the process fails before the caller observes completion, idempotency or transactions are required at the sink.

## 24. Remaining Limitations of CompletableFuture

CompletableFuture is an abstraction for a single future result, not a complete stream runtime.

You must still design:
- **Bounded concurrency:** avoid spawning too many futures and tasks at once.
- **Backpressure:** throttle new work when downstream cannot keep up.
- **Durability:** persist progress and state so process restarts do not lose computation.
- **Replay:** re-read inputs from a persisted cursor.
- **Distributed execution:** route dependencies across processes/machines.
- **Retry policy:** attempt limits, backoff, timeouts, and idempotency.
- **Cancellation:** coordinate cancelling stages and related resources.
- **Observability:** trace dependencies, queue waits, task durations, and per-node failures.

allOf can await multiple futures, but does not provide fail-fast policies, per-branch retries, active task limits, or state persistence for recovery. Those semantics must be built on top or delegated to a dedicated runtime.

## 25. Tool Selection Workflow

Before choosing an API for a pipeline, answer:

1. **Is the data finite or infinite?** An existing collection differs from a long-lived event feed.
2. **What is the computation structure?** Linear chain, fan-out/fan-in, dynamic graph, or feedback loop?
3. **Is asynchrony required?** One future result or a continuous stream of elements?
4. **Who regulates speed?** Are demand, bounded queues, and overflow policies needed?
5. **How long does state live?** Within one traversal, one request, one process, or across days?
6. **Is replay needed?** Does the source have durable cursors and sufficient retention?
7. **Where are failure boundaries?** Retry the entire pipeline, individual stages, keys, or partitions?
8. **Is distributed execution needed?** Single JVM or multiple workers on a cluster?
9. **Which ordering must hold?** Encounter order, per-key order, or global order?
10. **Who owns resources and cancellation?** How are files closed, requests cancelled, and workers stopped?
11. **Is the sink idempotent/transactional?** Can replay cause duplicate side effects?
12. **Can it be observed and tested?** How are metrics, tracing, checkpoint age, and failure injection designed?

Quick selection guide:
- Use Stream for finite collections, transformation chains, and aggregations.
- Use Parallel Stream when computations are independent, the source splits well, and benchmarks prove a benefit.
- Use CompletableFuture for a finite number of asynchronous tasks with dependencies.
- Use Flow/Reactive Streams when asynchronous streams with backpressure between publisher and subscriber are required.
- Use a stream-processing engine when partitioning, stateful processing, checkpoints, replay, and distributed execution are needed.

## 26. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating a Stream pipeline as a general DAG | Hard to express true dependencies and fan-out | Choose an abstraction with graph semantics |
| Reusing the same Stream object | IllegalStateException after terminal operation | Create a new pipeline from a re-traversable source |
| Traversing source multiple times for branches | Wastes I/O or reads inconsistent snapshots | Use teeing collector or controlled materialization |
| Using parallelStream for blocking I/O | Ties up workers while waiting | Use an appropriate executor and bound concurrency |
| Assuming parallelStream is faster | Splitting/combining overhead may exceed gains | Benchmark with real sources and workloads |
| Mutating shared state in map/filter | Race conditions and non-deterministic results | Use safe reductions/collectors |
| Using peek for mandatory side effects | Side effects might not run as expected | Place effects at explicit terminals/boundaries |
| Using flatMap as broadcast | Independent branches do not receive the same input | Use multicast or graph fan-out |
| Using CompletableFuture for infinite streams | Hard to manage demand and task counts | Use Reactive Streams |
| Assuming CompletableFuture has checkpoints | Process restart loses in-memory progress | Persist state/cursors or use a durable engine |
| Assuming Flow provides durability automatically | Backpressure does not equal replay | Integrate durable sources and recovery protocols |
| Ignoring sink idempotency | Retries can duplicate side effects | Event IDs, deduplication, or transactions |

## 27. Applied Exercise

An order-processing service needs to perform these steps:
- Read orders from an in-memory collection to generate an end-of-day report.
- For each order, read customer details and pricing tables from two independent services.
- Once both results return, calculate final price and write the invoice.
- During peak hours, order events arrive continuously; downstream may become slow.
- Workers may restart and must resume from where they left off.
- An invoice may be re-sent due to timeouts or retries.

**Questions:**

1. Is the end-of-day report suited for Stream or a general graph runtime? Why?
2. Which mechanism should orchestrate the two calls reading customer details and pricing tables?
3. Which primitive combines the two asynchronous results?
4. Why is parallelStream a poor choice for orchestrating the two service calls?
5. When events arrive continuously and the consumer is slow, which abstraction regulates demand?
6. What must be added so restarts can resume from the confirmed position?
7. How do you avoid writing an invoice twice when a timeout causes the producer to retry?
8. If only a finite workflow inside a single JVM is needed, is a distributed engine strictly necessary?

**Suggested Answers:**

1. Stream fits the end-of-day report because the data is already in memory, finite, and primarily needs filter/map/group/reduce.
2. Use CompletableFuture so both I/O calls run independently with appropriate executors.
3. thenCombine, or allOf paired with reading results.
4. Parallel Stream partitions traversal tasks; it does not model asynchronous dependencies, timeouts, and per-call failure policies.
5. Flow/Reactive Streams or an implementation supporting backpressure so the producer emits only according to demand.
6. Durable source cursors/offsets along with checkpoints of operator state and progress.
7. Use stable event IDs/idempotency keys and a sink with upsert/deduplication or appropriate transactions.
8. No. Only adopt a distributed engine when state, scale, checkpoint/replay, and multi-worker operations require it.

### Key Takeaways

**Java Streams are an API for a single traversal of data through a transformation chain and a terminal operation; Parallel Streams mainly split traversal into parallel tasks.** They do not provide a general-purpose graph runtime with fan-out/fan-in dependencies, per-node schedulers, asynchronous backpressure, durable state, checkpoints, and distributed recovery. Use CompletableFuture for finite dependency graphs, Flow/Reactive Streams for asynchronous streams with demand, and a stream-processing engine when stateful distributed execution is required. Choose abstractions based on required semantics, not merely concise syntax.
