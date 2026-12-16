# From Simple Expressions to Data-Processing Networks

## Learning Objectives

After this lesson, learners will be able to:

- Convert an arithmetic expression into a **data-dependency graph** and identify computations that can execute independently.
- Distinguish **processing nodes**, **data edges**, **inputs/outputs**, **fan-out**, **fan-in**, and **join**.
- Scale a graph from a single expression into a processing pipeline and network with multiple branches, sources, and sinks.
- Explain the conditions for a node to run, and the roles of the scheduler, queues, data synchronization, and **backpressure**.
- Read and write basic dataflow examples using Java `CompletableFuture`, and recognize when the Reactive Streams model is needed.
- Identify risks when a graph has state, failures, out-of-sync data arrivals, or side effects.

In **dataflow programming**, execution order is determined primarily by **which data is ready and which nodes depend on that data**. We describe transformations and dependencies as a graph; the system executes nodes once they have the appropriate inputs. This perspective applies from a simple expression all the way to ETL pipelines, event processing, distributed systems, and *reactive streams*.

## 1. Starting from an Expression

Consider the expression:

\[
z = (a+b)\times(c-d)
\]

With `a = 2`, `b = 3`, `c = 10`, `d = 4`, the result is `z = 30`.

A sequential program might be written as:

```java
int a = 2, b = 3, c = 10, d = 4;
int left = a + b;       // 5
int right = c - d;      // 6
int z = left * right;   // 30
```

However, the addition `(a+b)` and the subtraction `(c-d)` **do not depend on each other**. Only the multiplication needs to wait for both results. That is the structure a dataflow graph exposes clearly:

```mermaid
flowchart LR
    A["a = 2"] --> SUM["Add (+)"]
    B["b = 3"] --> SUM
    C["c = 10"] --> SUB["Subtract (−)"]
    D["d = 4"] --> SUB
    SUM --> MUL["Multiply (×)"]
    SUB --> MUL
    MUL --> Z["z = 30"]
```

Reading the graph from left to right:

1. Once `a` and `b` are present, the `Add` node can compute `left`.
2. Once `c` and `d` are present, the `Subtract` node can compute `right` without waiting for `Add`.
3. The `Multiply` node is triggered only after **both** `left` and `right` are ready.
4. The result `z` can be passed to another processing node, written to storage, or returned to the caller.

Core insight: **the order between `Add` and `Subtract` is not a correctness requirement of the program**. The order between each of those operations and `Multiply` is the mandatory constraint. The scheduler can run the two branches concurrently if resources exist, though there is no guarantee that parallel execution is always faster: scheduling and data-transfer overhead sometimes exceeds the computation itself.

### What Does the Graph Describe?

The graph can be represented as \(G=(V,E)\):

| Component | Meaning | In the example |
| --- | --- | --- |
| **Node / operator** | A data transformation, possibly with one or more inputs/outputs | `Add`, `Subtract`, `Multiply` |
| **Edge** | Dependency relationship and data path between nodes | `Add → Multiply` |
| **Source** | Produces input data for the graph | `a`, `b`, `c`, `d` |
| **Sink** | Consumes the final result or produces a side effect | Output `z` |
| **Token / data item** | A value or message passed along an edge | `5` from `Add`, `6` from `Subtract` |
| **Readiness condition** | Rule determining when a node has enough inputs to run | `Multiply` needs `left` **and** `right` |

At the expression level, the graph is a **DAG** (*directed acyclic graph*). We can find a valid topological order, such as `Add → Subtract → Multiply` or `Subtract → Add → Multiply`. Both preserve dependencies; the system can interleave or concurrently execute independent nodes.

**Note:** A graph edge can represent a concrete value, an asynchronous result (*future/promise*), a stream of items, or a completion dependency. How data is actually transferred depends on the framework; do not assume every edge is a separate queue.

## 2. From an Expression Tree to a Graph with Shared Results

A single expression typically forms a tree, but intermediate results can be **reused**:

\[
p = a+b,\qquad q = p\times c,\qquad r=p-d
\]

```mermaid
flowchart LR
    A[a] --> SUM["p = a + b"]
    B[b] --> SUM
    SUM --> MUL["q = p × c"]
    SUM --> SUB["r = p − d"]
    C[c] --> MUL
    D[d] --> SUB
```

Node `p` has **fan-out**: one output supplies data to multiple branches. The two branches after `p` can run independently. If `p` is an expensive operation, sharing its result avoids redundant computation, provided that data storage/sharing preserves correctness and proper lifecycle.

Conversely, when multiple branches enter a single node, we have **fan-in**. For instance, `Multiply` combines two values (`left`, `right`). With multi-element data streams, combining also requires a **matching rule**: by ID, by position, by time window, or by business key. Merely connecting two edges into a node does not guarantee two messages belong to the same entity.

| Composition pattern | Example | Key design question |
| --- | --- | --- |
| **Map / transform** | Normalize each record | Can the node process each item independently? |
| **Filter** | Drop invalid records | Will dropped records be logged, errored, or ignored? |
| **Fan-out / broadcast** | Send an event to two analyzers | Do branches need the same reference or copies of the data? |
| **Fan-in / join** | Combine inventory and risk score for the same order | Join on which key; wait at most how long? |
| **Merge** | Combine events from multiple sources | Does order across sources need to be preserved? |
| **Aggregate / reduce** | Compute total revenue per minute | Where is accumulated state kept; when does a group close? |
| **Sink** | Write to database, send result | How do we prevent duplicate writes or sends on retry? |

## 3. Scaling an Expression into a Processing Pipeline

A pipeline turns the output of one step into the input of the next:

```mermaid
flowchart LR
    SOURCE["Ingest data"] --> PARSE["Parse"]
    PARSE --> VALIDATE["Validate"]
    VALIDATE --> NORMALIZE["Normalize"]
    NORMALIZE --> AGG["Aggregate"]
    AGG --> SINK["Emit result"]
```

For access logs, for example: read HTTP events, decode JSON, drop malformed records, normalize URLs, count visits per route, and write statistics. Each step is a transformation with an input/output contract. We can add an error-handling branch after `Validate`, or split `Normalize` into independent nodes.

This pipeline has two common modes of operation:

- **Batch:** processes a finite dataset; a step may wait for the entire batch before executing (e.g., global `groupBy`).
- **Streaming:** items arrive continuously; downstream steps can start as soon as an appropriate item arrives, even before the source ends. Nodes can concurrently process different items at different stages.

Not every node in a pipeline processes items individually right away. Windowed aggregation, global sorting, or join nodes may need to retain state and wait for more data. **Streaming does not mean bufferless**, and a pipeline does not guarantee concurrent processing if every step runs on a single thread.

## 4. From a Pipeline to a Multi-Branch Network: Order Example

Let us build an order-processing network. Each order has `orderId`, product details, quantity, buyer, and timestamp. The system must both check inventory and compute a risk score before making a decision.

```mermaid
flowchart LR
    SRC["Order events"] --> PARSE["Decode"]
    PARSE --> VALID["Validate"]
    VALID -->|Valid| DEDUP["Deduplicate orderId"]
    VALID -->|Invalid| BAD["Error flow / DLQ"]
    DEDUP --> STOCK["Check stock"]
    DEDUP --> RISK["Score risk"]
    STOCK --> JOIN["Join by orderId"]
    RISK --> JOIN
    JOIN --> DECIDE["Decide"]
    DECIDE --> STORE["Persist result"]
    DECIDE --> EVENT["Emit outcome event"]
```

This is a **dataflow network** because it has multiple branches, multiple merge points, and multiple outputs:

1. `Decode` and `Validate` turn raw data into structured messages; invalid records follow a separate edge instead of crashing the whole stream.
2. `Deduplicate` identifies already-processed `orderId`s according to a specific policy and retention window. This is typically a **stateful** node.
3. `Check stock` and `Score risk` depend only on the validated order, so they can execute concurrently.
4. `Join by orderId` passes two results for the **same order** to `Decide`. When one branch is missing, the system needs a timeout, retry, or incomplete-data policy.
5. `Persist result` and `Emit outcome event` are **side effects**. They require deduplication, consistency, and dedicated error-handling rules.

For instance, the stock-check result for order `O-102` may arrive first, while the risk score for `O-101` arrives later. Joining merely by arrival order could cause the network to make the wrong decision. The `Join` node must match **on the exact `orderId` key**, along with version or time rules if data can be updated.

### How Does One Event Move Through the Network?

Suppose `O-101` is valid. After `Dedup`, the flow splits into two tasks:

| Branch | Input | Output |
| --- | --- | --- |
| Stock | `O-101` | `{orderId: "O-101", inStock: true}` |
| Risk | `O-101` | `{orderId: "O-101", riskScore: 0.12}` |
| Join | Two results with same `orderId` | `{orderId: "O-101", inStock: true, riskScore: 0.12}` |
| Decide | Joined result, assumed business threshold `< 0.50` | `APPROVED` |

Each node only needs to understand its own input and output contracts. When new data arrives, the network can decode `O-102` while `O-101` is undergoing risk scoring. That is **pipeline concurrency**: multiple items present simultaneously in different stages.

## 5. When Does a Node Run?

In a finite computation graph, a node is considered *ready* once all mandatory dependencies have completed. The scheduler can:

1. Find nodes with no unresolved dependencies.
2. Enqueue them for execution if resources are available.
3. When a node finishes, pass its result to downstream nodes.
4. Mark the next node eligible once all its inputs are ready.

In the expression from Section 1, `Add` and `Subtract` are initially ready; `Multiply` becomes ready only after both finish. In a streaming system, the general rule is similar but applies **per item, per group of items, or per data window**. A join node may be ready for `O-101` while not yet ready for `O-102`.

**Readiness does not mean immediate execution.** A ready node may still have to wait for CPU, threads, network connections, I/O resources, or concurrency limits. Adding more nodes does not automatically increase throughput if they contend for the same resource.

### Critical Path and Degree of Parallelism

Suppose `Add` takes 4 ms, `Subtract` takes 7 ms, and `Multiply` takes 2 ms, ignoring coordination overhead:

| Execution approach | Ideal total duration |
| --- | --- |
| Sequential: `Add → Subtract → Multiply` | `4 + 7 + 2 = 13 ms` |
| Two branches in parallel, then `Multiply` | `max(4, 7) + 2 = 9 ms` |

The longest path by processing time (here `Subtract → Multiply`) is the **critical path**. Adding resources to a node not on the critical path may not shorten final result latency. For continuous networks, you also care about **throughput** (items processed per second), queue depth, and tail latency percentiles, not just total latency for a single item.

## 6. Java Code: An Expression Becomes a `CompletableFuture` Graph

`CompletableFuture` lets you declare dependencies without manually writing `wait` statements between tasks. The following Java 17 example corresponds to the `(a+b) * (c-d)` graph:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExpressionDataflow {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Integer> left = CompletableFuture.supplyAsync(
                () -> 2 + 3, executor
            );

            CompletableFuture<Integer> right = CompletableFuture.supplyAsync(
                () -> 10 - 4, executor
            );

            CompletableFuture<Integer> result = left.thenCombine(
                right, (sum, difference) -> sum * difference
            );

            System.out.println("z = " + result.join()); // z = 30
        } finally {
            executor.shutdown();
        }
    }
}
```

Run the example using JDK 17 or higher:

```bash
javac ExpressionDataflow.java
java ExpressionDataflow
```

Analyzing the graph edges:

- `supplyAsync(..., executor)` creates two source tasks that can execute independently on the executor.
- `left.thenCombine(right, ...)` creates a combine node that **runs only when both futures complete successfully**.
- `result.join()` is the waiting point at the outer edge, where the program collects the final result; the code declares dependencies before waiting.
- `executor.shutdown()` stops accepting new tasks after existing ones finish; it does not replace cancellation, timeouts, or recovery if a task hangs.

In this tiny example, addition and subtraction are far too fast for parallelism to yield real gains; the code's goal is to express dependencies. Furthermore, `thenCombine` may execute the combining function on the thread that completes one of the futures, while `thenCombineAsync` variants can dispatch work to an executor. **`CompletableFuture` models asynchronous results and dependency branches; by itself, it does not provide backpressure for an unbounded stream of items.**

Common operators when building asynchronous graphs:

| API | Graph relationship | Scenario |
| --- | --- | --- |
| `thenApply(fn)` | One input → one synchronous transform | Transform a result after a future completes |
| `thenCompose(fn)` | Previous result → next future | Step 2 must invoke an async task based on Step 1's result |
| `thenCombine(other, fn)` | Two branches → one join node | Combine inventory and risk score |
| `allOf(futures...)` | Multiple branches → completion signal | Wait for a group of tasks; still must fetch results from each future |
| `exceptionally(fn)` / `handle(fn)` | Error- or result-handling branch | Convert an error into a fallback value or domain result |
| `orTimeout(...)` | Time limit on waiting for a result | Avoid waiting indefinitely on a branch |

In larger graphs, decide explicitly which tasks run on a CPU executor and which involve long-blocking I/O. Never spawn one future per message from an unbounded source without limiting in-flight tasks.

## 7. Continuous Processing Networks: Rates and Backpressure

In streaming, a source can emit faster than a consumer node. Suppose a source produces **1,000 messages/second**, while the `Aggregate` node processes only **600 messages/second**. Without blocking or throttling, the queue grows by an average of **400 messages/second**. After 60 seconds, the backlog can grow by about **24,000 messages** (assuming steady rates, no message loss, and no other intervening nodes).

When buffers grow unbounded, latency, memory usage, and overload risk all rise. **Backpressure** is the mechanism by which the consumer signals its capacity to accept data, helping limit the number of items being emitted or queued.

```mermaid
flowchart LR
    PRODUCER["Producer"] -->|"Data"| BUFFER["Bounded queue"]
    BUFFER -->|"Data"| CONSUMER["Consumer"]
    CONSUMER -.->|"Request N more items"| PRODUCER
```

Common measures include bounding queues, limiting concurrent tasks, throttling the source, scaling up slow nodes, or adopting a defined overflow policy. **You cannot simultaneously guarantee zero data loss, finite memory, and unbounded emission rate when processing rate stays below arrival rate over an extended period**; the system must block, persist durably, shed load, or change one of those conditions.

With **Reactive Streams**, the `Publisher`–`Subscriber`–`Subscription` protocol allows the subscriber to request a quantity of items via `request(n)`. This helps control *demand* across the stream, provided components honor the contract. Reactive Streams and `CompletableFuture` serve related but distinct needs:

| Property | `CompletableFuture<T>` | Reactive Streams / `Flow.Publisher<T>` |
| --- | --- | --- |
| Primary product | One final result or one error | Sequence of 0 to many items, finite or infinite |
| Combining dependencies | `thenApply`, `thenCompose`, `thenCombine` | Transform, filter, merge, join streams depending on library |
| Continuous stream throttling | No built-in demand/backpressure | `request(n)` and demand contract |
| Best suited for | Finite async tasks, DAGs | Continuous event pipelines, multi-element streams |

Java's `java.util.concurrent.Flow` defines interfaces in the spirit of Reactive Streams; it does not provide a full set of high-level operators like `merge`, `window`, or `join`. Those operators usually require external libraries or custom implementations. A `Publisher` also does not automatically solve replay, durable storage, partitioning, or exactly-once processing guarantees.

## 8. When the Graph Needs State, Time, and Loops

Arithmetic expressions have all inputs up front and do not need to remember previous runs. Real-world networks are more complex:

**State.** `Dedup` must remember seen `orderId`s; `Aggregate` needs running totals; a join may hold one branch's result while waiting for the other. In distributed execution, state must be keyed, have expiration rules, and have proper recovery mechanisms. Without those rules, memory can grow forever.

**Time.** Events may arrive late or out of order. You must distinguish *event time* (when an event actually happened) from *processing time* (when the system processes it). To count orders per minute by event time, a streaming system typically uses **windows** and **watermarks** (estimates of event-time progress), along with policies for late-arriving events. Processing clocks cannot fully substitute for event time when network delays vary.

**Cycles.** DAGs work well for finite dependencies, but some iterative problems (such as iterative optimization algorithms, feedback control, or updating state until convergence) require feedback edges. When cycles exist, you cannot simply run topologically like a DAG; you must define **initial state or initial tokens**, progress conditions, and stopping limits/criteria to avoid deadlock or infinite loops. Cyclic graphs are not wrong, but they have different execution semantics from the DAG of the opening expression.

**Failures and side effects.** If `Check stock` fails, the join needs timeout/retry rules or explicit error propagation; it must not hang forever. If emitting an event is retried after succeeding on the remote side when the acknowledgment was lost, the receiver may see a duplicate. Branches that write data or send notifications need deduplication keys, idempotent operations, or appropriate transactional/coordination designs. A valid dependency graph **does not by itself guarantee consistency across multiple services**.

Guarantees like *at-most-once*, *at-least-once*, or *exactly-once* depend on the data source, state store, checkpoints, replay mechanism, and destination system. They must not be inferred merely from using a DAG, futures, or a publisher.

## 9. Designing a Dataflow Network from Scratch

When expanding a transformation into a real processing network, answer these questions in order:

1. **What are the input/output data?** Define schemas, types, IDs, timestamps, and validity rules for each event.
2. **Which operations actually depend on one another?** Split independent steps into branches, while keeping an edge if a downstream step needs the upstream result.
3. **Where must data be joined or aggregated?** Specify join keys, windows, timeouts, ordering, and completion criteria; identify where state must be kept.
4. **Which nodes have side effects?** Document retry behavior, deduplication, compensation, or consistency guarantees with target systems.
5. **What are each node's capacity and resource limits?** Specify concurrency limits, queue sizes, backpressure, and overload behavior.
6. **When is execution considered complete or failed?** Describe success outputs, error branches, late data, cancellation, and recovery strategies.
7. **How is the graph observed?** Attach correlation IDs, emit throughput/latency/queue-depth metrics, log errors with context, and trace from source to sink.

A minimal contract table for the order example:

| Node | Input | Output / error cases | State to maintain |
| --- | --- | --- | --- |
| `Validate` | `RawOrder` | `ValidOrder` or `InvalidOrder` | Optional / none |
| `Dedup` | `ValidOrder` | Unseen order or duplicate branch | Key set with TTL / durable storage as required |
| `CheckStock` | `ValidOrder` | `StockResult(orderId, ...)` or service error | Usually none at node |
| `ScoreRisk` | `ValidOrder` | `RiskResult(orderId, ...)` or timeout | Usually none at node |
| `Join` | Two results with same `orderId` | `EnrichedOrder` or missing-data state | Pairing buffer with TTL |
| `Decide` | `EnrichedOrder` | `Decision` | None if rules are pure functions |
| `Persist` | `Decision` | Write confirmation / error | Idempotency key or appropriate transaction mechanism |

### Common Misconceptions

- **Drawing a graph and assuming the system automatically runs in parallel:** parallelism also depends on executors, concurrency limits, scheduling, and actual resources.
- **Treating a join as pairing the two records that arrive closest in time:** you must specify the correlation key and rules for missing/late data.
- **Giving every branch an unbounded queue:** when one sink slows down, backlog accumulates, increasing latency and exhausting memory.
- **Sharing mutable state across nodes without synchronization:** results become dependent on execution order and bugs become hard to reproduce.
- **Retrying tasks with side effects without deduplication:** can send notifications or record orders multiple times.
- **Confusing async with streaming:** one future producing one result differs from a publisher emitting many items with demand control.

## 10. Self-Check Exercise

Pass three orders through the network in Section 4. Illustrative rule: approve only when `inStock = true` **and** `riskScore < 0.50`.

| `orderId` | `inStock` | `riskScore` |
| --- | --- | --- |
| `O-201` | `true` | `0.22` |
| `O-202` | `false` | `0.11` |
| `O-203` | `true` | `0.78` |

Try answering on your own:

1. Out of the three orders above, which is approved under the assumed rule?
2. If the stock result for `O-202` arrives before the risk score for `O-201`, how must the join hold the data?
3. If the source emits 500 events/second and the sink processes 350 events/second for 20 seconds, roughly how many events will the queue grow by without backpressure?
4. If the risk-scoring step is slow, will adding threads to `Validate` reliably improve decision latency? Why or why not?

### Reference Answers

1. Only `O-201` is approved; `O-202` is out of stock, and `O-203` exceeds the risk threshold.
2. Match by `orderId`, temporarily storing each branch's result until its counterpart with the same key arrives, or handle timeout/expiration per policy.
3. It grows by approximately `(500 − 350) × 20 = 3,000` events, assuming steady rates and no throttling or data loss.
4. Not necessarily. If the critical path lies in the risk-scoring branch, optimizing `Validate` does not resolve that bottleneck.

## Conclusion

From the expression `(a+b)×(c-d)`, we already have the core ideas of dataflow: **nodes produce or transform data, edges express dependencies, and combining nodes run only when the appropriate inputs are ready**. When numeric values are replaced by records or events, we have a pipeline; when we add branching, joins, state, and multiple sinks, we have a data-processing network. At real-world scale, scheduling, backpressure, failures, event time, and consistency determine whether that network operates correctly and stably. This is the foundation for studying dataflow scheduling models, distributed processing, `CompletableFuture`, and Reactive Streams.
