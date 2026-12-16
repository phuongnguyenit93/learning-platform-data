# Suitable Problems and Limitations of the Dataflow Model

## 1. Seeing the Essence Before Choosing the Model

In **Dataflow Programming**, a program is described in terms of **processing nodes** and **edges that carry data or represent dependencies**. A node can run only when the inputs it needs are ready. Consequently, deciding which nodes can run concurrently comes from data and dependencies, rather than solely from statement order.

For example, when generating a quote, the system can fetch the **base price** and **shipping fee** concurrently; computing the **discount** requires knowing the base price; only then are everything combined into the final quote. The dependency graph can be represented as follows:

```mermaid
flowchart LR
    A["Fetch base price"] --> C["Calculate discount"]
    A --> D["Aggregate quote"]
    C --> D
    B["Fetch shipping fee"] --> D
    D --> E["Complete quote"]
```

Here, A and B can run in parallel, C waits for A, and D waits for A, B, and C. **Representing work as a graph does not automatically make a program faster**: gains appear only when there is sufficient independent work, an appropriate scheduling strategy, and data-exchange overhead does not outweigh the time saved.

To avoid confusion when evaluating:

- **Dataflow** addresses *the data conditions required for computations to execute*. A finite graph without cycles is commonly called a **DAG** (Directed Acyclic Graph).
- **Pipeline** is a style of organizing a processing flow where consecutive stages can overlap work on different pieces of data. A pipeline can be a dataflow graph, though dataflow can also branch and merge multiple paths.
- **Reactive Streams** focuses on asynchronous data streams and **backpressure** between emitter and receiver; it can be used to implement continuously running dataflow pipelines.
- **CompletableFuture** in Java helps express dependencies between asynchronous tasks, especially useful for finite task graphs. By itself, this API does not provide unbounded stream processing, distributed state storage, or cluster-wide orchestration.

Choose Dataflow when **dependencies among results** are the primary structure to manage. Pick specific tools based on whether data is finite or continuous, whether execution is single-process or multi-machine, and what state, failure, and latency requirements apply.

## 2. Well-Suited Problem Categories

### 2.1. Batch Data Processing: ETL, Analytics, and Reporting

An ETL flow typically includes reading multiple sources, cleaning, normalizing, partitioning, joining, aggregating, and writing outputs. Independent slices of data can be processed in parallel, while join/aggregation steps trigger once the relevant input branches produce results.

Example for a daily revenue report:

```text
Orders ───> Clean ──────┐
                        ├─> Join by order ID ─> Calculate revenue ─> Report store
Payments -> Normalize ──┘
```

Dataflow fits well because:

- **Explicit dependencies:** the join requires results from both branches; revenue calculation requires the joined data.
- **Data can be partitioned** by date, customer, order ID, or partition key to raise throughput.
- **Selective re-execution is easier** in systems supporting intermediate result storage and input versioning: one failed branch does not necessarily require recomputing every branch.
- **Good observability:** processing duration, record counts, error rates, and latency can be attached to each stage.

Practical limitations: large joins may require **shuffling** data across the network; a heavily skewed key (**data skew**) turns one partition into a bottleneck. A logically correct graph can still run slowly due to uneven partitioning or oversized intermediate data.

### 2.2. Asynchronous Tasks That Can Fan Out and Fan In

In a web service, rendering a user dashboard may require profile, balance, and notifications from three independent APIs. Executed sequentially, wait time is roughly the sum of all three calls; if they are independent and run concurrently, wait time typically approaches the slowest branch plus coordination and aggregation overhead.

Illustrative example: three sources take 80 ms, 120 ms, and 150 ms respectively; assuming no resource contention, sequential queries take roughly **350 ms**, whereas fan-out/fan-in takes a minimum of roughly **150 ms**. This is an ideal estimate, not a latency guarantee in a real system.

```mermaid
flowchart TB
    R["Dashboard request"] --> P["Read profile"]
    R --> B["Read balance"]
    R --> N["Read notifications"]
    P --> J["Combine results"]
    B --> J
    N --> J
    J --> O["Return response"]
```

This pattern suits **CompletableFuture** or similar abstractions: `thenCombine` waits for two results, `thenCompose` represents a dependent step spawning another asynchronous task, and `allOf` waits for multiple branches. You must add timeouts, concurrency limits, per-branch error handling, and cancellation when the caller no longer needs the result.

### 2.3. Continuous Event Streams: Logs, Metrics, Telemetry, and IoT

A real-time data collection system might perform:

```text
Event source -> Parse -> Validate -> Filter -> Partition by device
                                                      |
                                               1-minute window
                                                      |
                                               Compute metrics
                                                      |
                                              Alerts / Dashboard
```

Dataflow fits when each event passes through a clear sequence of transformations, can be processed by partition, and the system must ingest data continuously over long periods. Reactive Streams or a distributed stream processor supplies mechanisms a bare graph lacks: consumption **demand**, queue management, checkpoints and recovery, and late-event handling.

In particular, distinguish **event time** (when the event occurred) from **processing time** (when the application receives/processes it). When networks lag or devices backfill data, a 1-minute event-time window can receive late events; you need **watermarks**, wait windows, and policies to update or drop late results.

### 2.4. Graph Computation and Multi-Layer Dependency Workloads

Workloads such as multi-step image processing, machine learning training/inference graphs, dependency-graph build/test systems, or large analytical workflows generally fit when:

- Each node has well-defined inputs and outputs.
- Multiple independent branches can be scheduled concurrently.
- Intermediate results can be reused or cached when inputs do not change.
- Traceability is needed for which branch produced a result and which failed.

For example, building multiple independent libraries can run in parallel, while linking the application must wait for the libraries it uses. However, a **workflow engine**, a **build system**, and a **streaming engine** behave differently regarding retries, caching, state, and delivery guarantees; do not treat them as drop-in replacements merely because they all use DAGs.

### 2.5. Derived Computations in UIs or Reactive Models

An *order total* value depends on item prices, quantities, discount codes, and shipping fees. When an input changes, affected nodes can be recomputed based on the dependency graph. This case fits dataflow thinking because data drives updates, though you must avoid wasted redundant recomputations, dependency cycles, and unintended cascading state changes.

## 3. Limitations to Recognize Up Front

### 3.1. High Sequential Dependency: Hard to Achieve Real Parallelism

If each step strictly needs the output of the step immediately before it, the graph is just a chain:

```text
A -> B -> C -> D
```

In that case, graph orchestration does not reduce total duration for a single pass; most computation cost remains on the **critical path** (the longest dependency path). Improvement is possible only by optimizing individual steps, splitting data to overlap multiple *passes*, or changing the algorithm to remove some dependencies.

For example: a state-transition algorithm `s[n+1] = f(s[n])` must run steps of **the same state sequence** in order. Wrapping each loop iteration in Dataflow can increase overhead without corresponding benefit.

### 3.2. Shared State and Transactional Updates

The model is easiest to control when every node is a transformation with minimal side effects: the same input yields the same output. Yet real business logic often includes operations like deducting inventory, transferring money, or writing multiple tables consistently.

If two branches mutate a shared variable or resource, **race conditions**, lost updates, lock contention, or schedule-dependent outcomes can occur. A graph shows only declared data dependencies; it **does not automatically infer** hidden constraints inside a database or external service.

Mitigations depend on the problem:

- Design immutable data, passing results between nodes; minimize mutable shared state.
- Partition state by key and assign a single processing owner at a time per key when ordering is required.
- Use transactions, optimistic locking, idempotency keys, or suitable coordination mechanisms for side effects.
- Separate value calculation (parallelizable) from **committing** business changes (which requires consistency guarantees).

**Example:** calculating promotional options can be split into multiple branches, whereas *recording a payment transaction* cannot be treated as a simple map step retried endlessly without duplicate checks.

### 3.3. Backpressure: Source Faster Than Sink

In streaming, if data generation rate exceeds sustainable processing rate, queues grow over time and eventually increase latency or exhaust memory.

Let `λ` be the event arrival rate (events/s) and `μ` be the processing rate (events/s). When `λ > μ` continuously without control mechanisms, queue size grows approximately as:

```text
Backlog growth after t seconds ≈ (λ − μ) × t
```

For example, a source emits 1,200 events/second while the receiver processes only 900 events/second: after **60 seconds**, the queue grows by roughly **18,000 events**, excluding any existing backlog. If each event plus metadata takes an average of 2 KiB, that growth alone is around **35 MiB**; real usage can be higher due to object, buffer, and runtime overhead.

Measures to consider include **demand-based backpressure**, bounded queues, concurrency limits, pausing the source, durable persistence in a broker, partitioning, autoscaling, or intentionally **dropping/sampling** when business rules allow. Not every source can be slowed down: physical devices or external systems may keep emitting, so a full-queue policy is necessary.

### 3.4. Scheduling, Data-Transfer, and Distribution Overhead

More nodes do not mean faster execution. For tiny computations, the cost of task creation, context switching, data serialization, network transfer, barrier synchronization, and checkpointing can exceed the computation itself.

For instance, distributing millions of single additions across remote workers is usually less efficient than adding in memory within one process. Standard remedies are **fusing small transformations**, choosing reasonable batch sizes, and placing related computations close to data.

In distributed systems, you must also consider data locality, shuffle counts, network bandwidth, worker resources, partition skew, and **stragglers** (a single slow branch delaying an entire join).

### 3.5. Loops, Feedback, and Termination Conditions

DAGs represent finite workloads with one-way dependencies very well. However, iterative algorithms converging to a result, feedback control, or cyclic task networks require extra semantics:

- **Initial state / initial tokens** so a feedback loop has data to start with.
- **Termination conditions** or iteration limits to avoid infinite execution.
- **Loop delays / iteration boundaries** to distinguish the current iteration's output from the next iteration's input.
- **Deadlock/livelock detection** when multiple nodes wait on one another.

An engine supporting only pure DAGs may not handle cycles directly. When the dominant logic is a heavily stateful loop, a sequential algorithm, actor model, or specialized iterative processing engine is sometimes clearer and more efficient.

### 3.6. Failures, Retries, and Side-Effect Correctness

A failing node can deprive dependent nodes of data to run. Retrying a task after a timeout is not automatically safe: the old task may **have succeeded in writing**, with only the response lost, so re-running can easily create duplicate records or transactions.

Specify explicitly:

| Question | Why does it affect design? |
| --- | --- |
| Can the node be re-run with the same input? | Retries are safer with pure computations or idempotent writes. |
| Must data preserve strict ordering per key? | Increasing parallelism can scramble order without constraints. |
| Where are *at-most-once*, *at-least-once*, or *exactly-once* guaranteed? | Pipeline delivery guarantees do not automatically ensure final side effects happen once. |
| Is there checkpointing / state restoration? | Failure recovery must reconstruct both data and committed state. |
| Are there processing deadlines and fallbacks? | One hung branch can stall an entire join; timeouts and missing-data policies are needed. |

**End-to-end exactly-once** usually requires coordinating checkpoints, source, state, and sink; with external systems like payment APIs, appropriate idempotency/transactional mechanisms are still needed. Do not deduce from an engine's "exactly-once" claim that every application side effect is automatically exactly-once.

### 3.7. Overly Dynamic or Hard-to-Observe Graphs

If the number of nodes, branch types, and dependencies change per input at runtime, a static DAG can be hard to express or grow huge. You need a runtime supporting **dynamic fan-out**, expansion limits, task lifecycles, and resource reclamation.

Multi-branch graphs also complicate debugging: an error surfacing at a final node may stem from a bad value at an initial node, while execution order varies from run to run. Logs with correlation IDs, per-edge tracing, per-stage metrics, and data lineage help trace root causes.

## 4. Java Example: Expressing Dependencies with CompletableFuture

The example below runs on **Java 11+**. It simulates two independent data fetches: base price and shipping fee. Discount depends on base price; the final quote must wait for both shipping fee and discount.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class QuoteDataflow {
    private static final ExecutorService POOL =
            Executors.newFixedThreadPool(4);

    static CompletableFuture<Integer> fetchBasePrice() {
        return CompletableFuture.supplyAsync(() -> 100, POOL);
    }

    static CompletableFuture<Integer> fetchShippingFee() {
        return CompletableFuture.supplyAsync(() -> 15, POOL);
    }

    static CompletableFuture<Integer> fetchDiscount(int price) {
        return CompletableFuture.supplyAsync(
                () -> price >= 100 ? 10 : 0, POOL);
    }

    static CompletableFuture<Integer> createQuote() {
        CompletableFuture<Integer> basePrice = fetchBasePrice();
        CompletableFuture<Integer> shippingFee = fetchShippingFee();

        return basePrice.thenCompose(price ->
                fetchDiscount(price).thenCombine(
                        shippingFee,
                        (discount, fee) -> price - discount + fee))
                .orTimeout(2, TimeUnit.SECONDS);
    }

    public static void main(String[] args) {
        try {
            System.out.println(createQuote().join()); // 105
        } finally {
            POOL.shutdown();
        }
    }
}
```

Dependency analysis:

1. `fetchBasePrice()` and `fetchShippingFee()` are started independently.
2. `thenCompose` starts `fetchDiscount(price)` only after the base price is ready and flattens the asynchronous result, avoiding `CompletableFuture<CompletableFuture<Integer>>`.
3. `thenCombine` waits for both the discount and shipping fee results, then computes the total.
4. `join()` is placed only at the console program boundary to print the result. In an asynchronous request handler, return the future/stage to the caller rather than blocking per branch.

Operational notes: `orTimeout` completes the future exceptionally on expiration but **does not guarantee canceling running work**. Configure real timeouts on I/O calls, bounded executors, fallback policies, and exception handling. Heavy compute callbacks should be placed on an appropriate executor instead of occupying I/O completion threads. This demo uses mock data and does not replace a production service.

## 5. Reactive Streams Example: Why Demand Matters

In Java, `java.util.concurrent.Flow` interfaces represent Publisher, Subscriber, and Subscription roles. A Subscriber can signal `request(n)` to request at most `n` subsequent items under the stream contract. The minimal example below receives one item at a time, requesting the next item only after processing finishes:

```java
import java.util.concurrent.Flow;

public class OneByOneSubscriber
        implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        System.out.println("Processed: " + item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Done");
    }
}
```

`request(1)` helps the Subscriber control **outstanding unfulfilled items** from a protocol-compliant Publisher; this example only illustrates demand under synchronous processing. In real systems, if writing data asynchronously, request more only after the corresponding work completes or when sufficient capacity remains. Backpressure does not eliminate all buffers: sources, operators, or brokers can still hold data and must have explicit limits. For write errors, choose cancel/retry/dead-letter rules per business needs.

**Distinction:** Dataflow defines processing dependencies; Reactive Streams specifies how to emit and receive an asynchronous stream under rate pressure. The two ideas complement each other but are not identical.

## 6. Decision Table: When to Favor and When Not to Favor Dataflow

| Problem signal | Suitability | Reason / condition |
| --- | --- | --- |
| Multiple independent branches requiring a join on completion | **High** | Graphs express fan-out/fan-in well and leverage concurrency easily. |
| Partitionable ETL or batch workloads | **High** | Supports dependency management, pipelining, and per-partition scheduling. |
| Continuous event streams with variable rates | **High with streaming mechanisms** | Requires backpressure, bounded buffers, checkpoints, and late-event policies. |
| Build/test with a clear dependency graph | **High** | Independent nodes can run in parallel and outputs can be cached. |
| A chain of operations always depending on the previous result | **Low for speedup** | Critical path is nearly sequential; graph overhead may not pay off. |
| Multi-step transactions on shared mutable state | **Requires other mechanisms** | Dataflow does not automatically provide atomicity or isolation. |
| Loops to convergence or complex feedback | **Conditional** | Requires defining state, iterations, initial tokens, and termination criteria. |
| Tiny tasks, slow network, very high node count | **Potentially low** | Scheduling/serialization/shuffle cost can exceed computation time. |
| Strict global ordering required for all events | **Conditional** | Parallelization must preserve ordering; concurrency may need to be reduced. |

There is no universal node-count or event-rate threshold for deciding. Measure latency, throughput, CPU, memory, intermediate data size, and operational cost in the target environment.

## 7. Process for Evaluating a Dataflow Design

### Step 1 — Map Real Dependencies

Write down the **inputs and outputs** of each stage and which edges strictly require waiting for a result. Separate data edges from business constraints such as write ordering, record locks, transactions, or API limits. If nearly every node forms a single chain, parallel speedup for a single pass will be small.

### Step 2 — Characterize Load and Partitionability

Distinguish finite batch from continuous stream; examine average arrival rates, load spikes, item sizes, and key-distribution skew. Identify which transformations are item-independent and which must join, group, sort, or maintain windowed state.

### Step 3 — Budget Resources and Latency

Measure per-stage duration, read/write cost, queue depth, concurrent tasks, and the critical path. Calculate potential backlog if the source emits faster than the sink processes. For distributed graphs, add network transfer volume and shuffle overhead.

### Step 4 — Define Error and State Semantics

Identify which nodes may be retried, which have side effects, idempotency keys, ordering requirements, timeouts, cancellation, checkpoints, and recovery methods. When a branch fails, define clearly: abort the whole workflow, return partial results, use fallback values, or route records to a dead-letter queue.

### Step 5 — Choose the Minimal Implementation Meeting Requirements

- **Finite problem inside one Java service:** start with `CompletableFuture`/Executor when dependencies are simple and I/O wait dominates.
- **Continuous stream inside one application:** consider libraries supporting Reactive Streams and subscription/backpressure management.
- **Large data or multi-machine processing:** use distributed batch/stream engines managing partitions, state, fault tolerance, and checkpoints.
- **Long-running multi-step business workflows with approvals/compensation:** consider workflow orchestration and appropriate transaction/saga patterns.

### Step 6 — Prototype and Validate with Metrics

Compare sequential, parallel, and ramp-up load runs. Track **p50/p95/p99 latency**, throughput, backlog size, wait time on the critical path, retry rates, duplicates, and resource consumption. A design is better only when it improves key metrics while preserving correctness requirements.

## 8. Three Scenarios to Practice Architecture Selection

**Scenario A — Product page:** each request must fetch price, stock, and shipping info from three independent services, then assemble a response. **Hint:** use fan-out/fan-in via `CompletableFuture` or async composition; set per-branch timeouts, connection limits, and missing-data policies. Measure p95 latency before and after.

**Scenario B — 50,000 sensor events/second:** filter, group by device, compute windowed averages, and persist results. At times, the consumer can temporarily process only 40,000 events/second. **Hint:** streaming dataflow partitioned by device, bounded buffers or durable broker, backpressure, checkpoints, and late-event handling. Without backlog control, after a 30-second peak the backlog grows by roughly **300,000 events**.

**Scenario C — Bank transfer between two accounts:** must debit, credit, and record history as one consistent business outcome. **Hint:** fee calculation or limit checks can branch if independent; updating balances and recording the transaction must rely on transactions or a suitable coordination protocol. Never use blind retries for monetary side effects.

Verify your own design with four questions: **Which inputs are truly independent? If a node is slow or fails, which branches are affected? If the source outpaces the sink, where does the data go? If a task re-runs, does the business outcome remain correct?**

## 9. Key Takeaways

Dataflow shines when there are **clear data dependencies**, work is **branchable or partitionable**, and multiple nodes can make progress concurrently. The hardest parts lie not in drawing a DAG, but in the **critical path, shared state, side effects, backpressure, distribution overhead, and failure recovery**. For real projects, treat the graph as a way to express dependencies; performance and correctness guarantees must still be designed, measured, and verified explicitly.
