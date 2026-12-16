# Representing Computations as Directed Graphs

## 1. Why Represent Computations as Graphs?

In **dataflow programming**, a program is described as a set of data transformations and the dependency relationships between them. Instead of taking statement order as the starting point, we ask: **which computation needs the result of which computation?** A directed graph is a visual and executable way to answer this question.

For example, suppose we need to evaluate the expression:

\[
z = (x+y)\times(x-y)
\]

We could write sequentially `a = x + y; b = x - y; z = a * b`. However, `a` and `b` do not depend on each other: both only need `x` and `y`. The graph makes this explicit, enabling the runtime to execute the two independent computations in parallel and then combine the results.

Within the scope of **DATAFLOW_PROGRAMMING**, this graph model serves as the foundation for designing pipelines, dependency-based scheduling, coordinating asynchronous tasks, handling streams with backpressure, and distributing work across multiple processes or machines. This lesson focuses on **how to accurately represent a computation as a directed graph** and how to interpret the execution semantics of that graph.

After this lesson, you will be able to:

- Identify vertices, edges, dependency direction, input/output ports, and intermediate results of a computation.
- Convert an expression or processing chain into a **Directed Acyclic Graph (DAG)**, recognizing independent branches and synchronization points.
- Explain when a vertex is allowed to execute and why the execution order can change while still producing the correct result.
- Recognize cases where state, queues, branch conditions, or dataflow control mechanisms must be added.

## 2. Basic Model: Vertices, Edges, and Data Transfer Direction

A directed graph is denoted \(G=(V,E)\), where:

- \(V\) is the set of **vertices/nodes**: typically representing an operation, a task, or a data source/sink.
- \(E\subseteq V\times V\) is the set of **directed edges**: an edge \(u\to v\) indicates that data or a dependency signal is produced at \(u\) and consumed by \(v\).

For a computation graph, each processing vertex \(v\) can be associated with a function \(f_v\). If the inputs to \(v\) are \(d_1, d_2,\ldots,d_k\), the output is computed by \(f_v(d_1,d_2,\ldots,d_k)\). A vertex is ready only when **the required inputs for that execution** are available and its activation conditions are satisfied.

| Component | Meaning | Example |
|---|---|---|
| Source vertex | Provides initial data | `x`, `y`, incoming events from an API |
| Processing vertex | Performs data transformation | `add`, `subtract`, `multiply` |
| Directed edge | Carries a value/dependency from producer to consumer | `add → multiply` |
| Input port | Location receiving an argument of a vertex | `multiply.left`, `multiply.right` |
| Output port | Location emitting a result; there may be multiple ports | `parse.value`, `parse.error` |
| Sink vertex | Publishes or persists the result | `result`, output file, sink |

**The arrow direction is the direction of data dependency**, not an arbitrary order of statements in source code. If `A → B`, `B` cannot use the result from `A` before `A` produces that result. If there is no dependency path between `A` and `B`, the graph does not enforce a single execution order between the two vertices.

In a detailed representation, edges should be bound to **source ports and target ports**, such as `(sum.out → product.left)` and `(difference.out → product.right)`, to avoid confusing argument positions for non-commutative operations like subtraction or division. An edge can carry a typed value, a record, a `Future` that will complete, or consecutive items in a stream; how data is consumed depends on the specific execution model.

## 3. Building a Graph for a Concrete Expression

Revisit \(z=(x+y)\times(x-y)\) with \(x=8\), \(y=3\).

```mermaid
flowchart LR
    X["x = 8"] --> S["Add (+)"]
    Y["y = 3"] --> S
    X --> D["Subtract (-)"]
    Y --> D
    S --> M["Multiply (×)"]
    D --> M
    M --> Z["z = 55"]
```

This graph has two independent branches: the addition branch produces `11`, and the subtraction branch produces `5`. The multiplication vertex waits for **both** inputs and then produces `55`. Source vertices `x` and `y` have *fan-out*: the same value can be sent to multiple receiving vertices without recomputing the source value.

| Vertex | Required Inputs | Operation / Output | Direct Dependencies |
|---|---|---|---|
| `x`, `y` | None (already provided) | `8`, `3` | None |
| `sum` | `x`, `y` | `8 + 3 = 11` | `x`, `y` |
| `diff` | `x`, `y` | `8 - 3 = 5` | `x`, `y` |
| `product` | `sum`, `diff` | `11 × 5 = 55` | `sum`, `diff` |
| `result` | `product` | Publish `55` | `product` |

The process of converting an expression into a graph can be carried out in the following steps:

1. Identify the **root inputs** and the outputs that need to be produced.
2. Break the expression into **atomic operations**: each operation becomes a processing vertex.
3. For each argument of an operation, connect an edge from the **vertex that produces the argument** to the corresponding input port.
4. Reuse a single vertex when multiple operations consume **the same intermediate result**; avoid duplicating side-effecting tasks just to split branches.
5. Mark the final outputs and check whether any vertex references data that has not been produced.

Keep in mind: the graph specifies **the conditions under which execution is permitted**, whereas the scheduling algorithm decides **when and which resources are actually used**. Two independent computations *can* run in parallel, but they do not necessarily run in parallel if there is only one execution thread or if coordination overhead outweighs the benefit.

## 4. Common Dependency Structures

### 4.1. Pipeline (linear chain)

```mermaid
flowchart LR
    A["Read data"] --> B["Normalize"] --> C["Validate"] --> D["Write result"]
```

Each step uses the output of the previous step. For **a single record**, the steps have a before–after relationship. For **multiple records**, stages can process different records concurrently when the pipeline supports streaming and has appropriate buffering.

### 4.2. Fork and join

```mermaid
flowchart LR
    A["Order"] --> B["Calculate shipping fee"]
    A --> C["Calculate tax"]
    B --> D["Total amount"]
    C --> D
```

The `Order` vertex distributes data to two branches (*fork*). The `Total amount` vertex requires results from **both** branches (*join*). When implementing this, you must ensure the branches are correlated by **the same order**, such as an `orderId` key; if correlated by the wrong key, the computation may complete yet yield an incorrect result.

### 4.3. Optional inputs, conditionals, and selective merging

Not every vertex with multiple incoming edges waits for all of them. For example, a *merge* vertex can take items arriving from **any one of multiple sources**, whereas a *join* vertex requires a complete matching set of inputs. With `if/else`, only the selected branch needs to produce a result; you must not mechanically apply an "wait for all branches" rule.

Therefore, to accurately represent a real system, in addition to directed edges, you must specify the **firing rule** of each vertex: wait for all, wait for one source, wait on a condition, group by a time window, or correlate by key.

### 4.4. Data edges and control dependencies

Two operations might not exchange a value yet still must follow a specific order—for example, `write file A` must complete before `delete file A`. In that case, a separate **control dependency edge** can be used. If all edges are lumped together as "input data", the edge type must be clearly annotated; otherwise, readers can easily misunderstand what value actually flows across the edge.

## 5. DAGs and Topological Order

A **DAG (Directed Acyclic Graph)** is a directed graph **containing no cycles**. For finite computations without feedback, a DAG is very convenient because at least one **topological order** always exists: every vertex appears **after all vertices it depends on**.

For the example in Section 3, both of these orders are valid:

```text
x, y, sum, diff, product, result
x, y, diff, sum, product, result
```

`sum` and `diff` can swap positions without violating any dependency. Conversely, `product` cannot appear before `sum` or `diff` in a valid topological order.

One way to find a topological order is **Kahn's algorithm**:

```text
indegree[v] = number of incoming edges to v
ready = all vertices with indegree equal to 0
order = []

while ready is not empty:
    v = remove a vertex from ready
    append v to order
    for each edge v → w:
        indegree[w] -= 1
        if indegree[w] == 0:
            add w to ready

if number of vertices in order < number of vertices in V:
    report error: the graph still contains a cycle
else:
    return order
```

The algorithm runs in \(O(|V|+|E|)\) time when using an adjacency list and a queue. It verifies the **static dependency order**; in an asynchronous dataflow runtime, a vertex must also check whether its corresponding values are actually ready, whether a preceding task failed, and whether its activation condition is satisfied.

An **adjacency list** representation for the computation example is:

```text
x       -> [sum, diff]
y       -> [sum, diff]
sum     -> [product]
diff    -> [product]
product -> [result]
result  -> []
```

In a real runtime, adjacency lists are often accompanied by port metadata, data types, task identities, error policies, and resources. For parallel edges between the same two vertices connecting different ports, each edge must be preserved separately rather than using a set of adjacent vertices that loses port information.

## 6. Readiness-Based Scheduling

Instead of hardcoding "the second vertex runs after the first vertex", a scheduler can maintain a set of **ready** vertices. For a one-shot DAG execution, the idea is:

```text
When input sources are ready, store values at the corresponding ports.
Whenever a vertex produces a result:
    deliver the result to the target ports of outgoing edges.
    for each receiving vertex:
        if all required ports have data and it has not run yet:
            place that vertex into the ready queue.
A worker takes a ready vertex, executes the operation, and emits outputs.
```

The **invariant to preserve** is that no vertex consumes data that has not yet been produced for the current computation. The graph describes *potential parallelism*; the number of workers, priority policies, memory pressure, and resource limits determine the actual level of parallelism.

For example, suppose once `x` and `y` are ready:

| Task | Assumed processing time |
|---|---:|
| `sum` | 2 ms |
| `diff` | 3 ms |
| `product` | 4 ms |

If the three operations run sequentially: \(2+3+4=9\) ms. If `sum` and `diff` run concurrently on two workers, the **critical path** length is \(\max(2,3)+4=7\) ms, excluding startup, communication, and scheduling overhead. These numbers are an illustrative example; for tiny addition/subtraction operations, creating tasks and synchronizing usually **costs more** than the operations themselves.

In general, for each vertex \(v\) with processing time \(t(v)\), the earliest completion time of the DAG under sufficient resources is:

\[
T(v)=t(v)+\max_{u\in pred(v)} T(u)
\]

where the maximum is \(0\) if \(v\) has no predecessors. The earliest time to complete the entire graph is \(\max_{v\in outputs}T(v)\). This is a **lower bound** assuming sufficient resources and zero overhead; it does not guarantee that a real runtime will achieve that exact duration.

## 7. Implementing a DAG with `CompletableFuture` in Java

`CompletableFuture` allows describing asynchronous computations as vertices and composing them via dependencies. The example below maps directly to the graph \((x+y)\times(x-y)\), using Java 17 or later and only the standard library:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowGraphDemo {
    public static int calculate(int x, int y) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            // Two independent vertices: both read x, y, without waiting on each other.
            CompletableFuture<Integer> sum =
                    CompletableFuture.supplyAsync(() -> x + y, executor);

            CompletableFuture<Integer> diff =
                    CompletableFuture.supplyAsync(() -> x - y, executor);

            // Join vertex: only runs when both sum and diff complete successfully.
            CompletableFuture<Integer> product =
                    sum.thenCombine(diff, (a, b) -> a * b);

            // Wait at the program boundary; do not block workers when joining branches.
            return product.join();
        } finally {
            executor.shutdown();
        }
    }

    public static void main(String[] args) {
        System.out.println(calculate(8, 3)); // 55
    }
}
```

Save as `DataflowGraphDemo.java`, then compile and run with:

```bash
javac DataflowGraphDemo.java
java DataflowGraphDemo
```

Meaning of each component:

| Java component | Vertex or edge in the graph |
|---|---|
| `supplyAsync` | Creates a source/transform task running asynchronously on an executor |
| `CompletableFuture<Integer>` | Handle holding a result that will become ready in the future |
| `sum.thenCombine(diff, fn)` | Two-branch join vertex requiring both results |
| `join()` | Waits for and retrieves the final result at the synchronous boundary |
| `ExecutorService` | Execution resource, not the dependency graph itself |

Note: when no executor is passed to `thenCombine`, the combining function may run on the thread that completed either future or on the calling thread depending on the situation; **do not assume** it always runs on a separate worker. If CPU-intensive combining work needs to run on a specific executor, use `thenCombineAsync(other, fn, executor)`.

`CompletableFuture` operators reflect different dependency patterns:

- `thenApply`: transforms **one** result (`A → B`).
- `thenCompose`: creates the next asynchronous task based on the previous result and chains the futures (`A → async B`), avoiding `CompletableFuture<CompletableFuture<T>>`.
- `thenCombine`: combines results from **two independent branches** (`A, B → C`).
- `allOf`: waits for multiple futures to finish; you must read the result from each corresponding future if you want to use their values.
- `exceptionally`, `handle`, `whenComplete`: define error-handling paths or completion hooks; these operators differ in their semantics for replacing results and propagating errors.

If a vertex fails, dependent futures normally complete exceptionally and normal combining functions do not run. `join()` may throw `CompletionException` wrapping the cause. In real-world problems, you must decide which errors fail the entire DAG and which can be turned into fallback values, along with timeouts, task cancellation, and resource cleanup. Graph edges must express both data contracts and **error semantics**, not merely connecting lines.

## 8. From One-Shot Graphs to Continuous Data Streams

The graphs in previous sections address **a single set of inputs**. When a source continuously emits events, the same graph structure can be used to process many **tokens/records**:

```mermaid
flowchart LR
    S["Event source"] --> P["Parse"]
    P --> F["Filter"]
    F --> G["Group / Aggregate"]
    G --> O["Sink"]
```

In this case, an edge can be a **channel** carrying many items over time rather than a single value. The problem goes beyond "has the input arrived?" and also includes:

- **Correlating the right records:** two branches must agree on which key, window, or event is being joined; do not arbitrarily pair the *n*-th item of branch A with the *n*-th item of branch B if they can filter, delay, or drop data differently.
- **Ordering:** parallelization may cause results to complete out of input order; if order must be preserved, you must define a reordering mechanism or sequential processing per key.
- **Backpressure:** if a downstream vertex is slow, edge queues can grow unboundedly. You need bounded queues, concurrency limits on in-flight tasks, *demand* signals, or appropriate overflow policies.
- **Failures and retries:** re-executing a vertex with side effects can create duplicate records without idempotency or proper processing guarantees.

For example, **Reactive Streams** uses a `Publisher → Subscriber` model: the receiver requests a number of items via `request(n)` to regulate emission rate. In Java, `java.util.concurrent.Flow` provides the `Publisher`, `Subscriber`, `Subscription`, and `Processor` interfaces. They help implement streaming edges with a demand mechanism; a DAG diagram alone does not automatically create backpressure.

Therefore, distinguish between the **logical graph** (who depends on whom) and the **physical execution plan** (how many workers exist, where buffers reside, which protocol transfers data, and which machines run tasks). Two implementations can share the same logical graph yet differ in throughput, latency, and resource usage.

## 9. Cyclic Graphs: Feedback and State

Not every dataflow graph is a DAG. State-updating systems, feedback controllers, or stream processors often need to express an edge returning to an earlier vertex. For example, a running sum:

\[
s_{t+1}=s_t+x_t,\qquad s_0=0
\]

```mermaid
flowchart LR
    X["x at step t"] --> A["Add"]
    D["State s(t), initially 0"] --> A
    A --> OUT["s(t+1)"]
    A -->|"store for next step"| D
```

If all edges above were interpreted as dependencies **within the same computation step**, the cycle `D → A → D` would cause the two vertices to wait on each other. To run, `D` must be a **state/delay element**: at step `t`, it emits `s_t` from the previous step (or the initial value `0`), and then receives `s_{t+1}` for use at step `t+1`. Thus, dependencies within **each time step** can still be unrolled into a DAG.

Feedback loops must clearly define **initial values, state consumption/update timing, stopping conditions, and progress strategies**. A cycle lacking an initial token or a data source can deadlock; an unbounded loop without load limits can exhaust resources. Topological sorting applies directly only to DAGs; encountering a cycle does not automatically mean a program is wrong, but it must have an explicit state/delay model or iteration semantics.

## 10. Designing an Executable and Testable Graph

When turning a computation or pipeline into a graph used in a system, check the following questions:

| Question | Common failure if ignored | Mitigation |
|---|---|---|
| Does each vertex receive the right data at the right port? | Swapped inputs for subtraction/division, wrong data types | Define named and typed ports; validate edges when building the graph |
| When does each vertex execute? | `join` waits on the wrong branch; `merge` accidentally waits on all branches | Declare firing rules and completion conditions |
| Are there circular dependencies? | Hanging due to mutual waiting | Detect cycles; add state/delay if feedback is intentional |
| Are independent branches truly independent? | Race conditions when mutating shared variables | Prefer immutable data, avoid side effects, or synchronize explicitly |
| Does any vertex repeat expensive work? | Recomputing the same result, sending duplicate network requests | Reuse intermediate results when valid; consider caching |
| What if input throughput exceeds output capacity? | Unbounded queue growth, rising latency, out-of-memory errors | Bound in-flight/buffers, apply backpressure |
| What if a vertex fails, is cancelled, or times out? | Whole graph waits forever or writes duplicates | Specify error policies, timeouts, retries, and idempotency |
| How does a distributed graph transfer data? | Network overhead, out-of-order items, stale data | Attach correlation IDs, serialize data, and define node/machine boundaries |

A practical way to verify correctness is **tracing a small dataset**: record values on every edge, compare each vertex's output against the original computation, and try reordering the execution of independent vertices. Then test **invalid inputs, missing data, out-of-sync arrivals, and large record volumes**. For pure operations, changing the order between independent vertices does not alter the result; for side effects or shared state, corresponding constraints must be added to the model.

## 11. Practice Exercises

**Exercise 1 — Draw the DAG yourself.** Given \(r=(a\times b)+(a\times c)\), draw the vertices and edges, point out the two multiplications that can run in parallel, and find a valid topological order. Follow-up: to reduce the number of multiplications, can you rewrite it as \(a\times(b+c)\)? Does the transformation still yield an equivalent result when using floating-point numbers or operations with side effects?

**Exercise 2 — Find the critical path.** A DAG has `A → C`, `B → C`, `C → D`, with vertex durations `A=4 ms`, `B=7 ms`, `C=2 ms`, `D=3 ms`. Assume `A` and `B` are ready together, there are enough workers, and coordination overhead is ignored. Compute the sequential time and the earliest completion time.

**Exercise 3 — Distinguish join and merge.** A pipeline collects payments from two different gateways. In which scenario should it wait for **two confirmations for the same transaction** (*join*), and in which scenario should it process **whichever payment arrives first** (*merge*)? What correlation key is needed to avoid mismatching transactions?

**Suggested answers:**

- Exercise 1: Two vertices `multiply(a,b)` and `multiply(a,c)` both depend on `a` and one other input, followed by `add` waiting on both. Order: `a, b, c, multiply1, multiply2, add` (the two multiplications can be swapped). The algebraic rewrite is valid for mathematical real numbers, but with floating-point numbers it may differ due to rounding/overflow; when side effects exist, it cannot be assumed equivalent.
- Exercise 2: Sequential \(4+7+2+3=16\) ms. The critical path goes through `B → C → D`, so earliest completion is \(7+2+3=12\) ms.
- Exercise 3: When two confirmations are required for the same transaction, join by `transactionId`; when independent payment events arrive from two sources, merge them, keeping an ID on each event for deduplication and reconciliation.

## 12. Conclusion

A computation is represented as a directed graph when **vertices represent operations**, **edges represent data/dependencies**, and **firing rules specify when an operation is eligible to run**. For DAGs, topological order and critical paths help explain correctness and parallelism. When moving to real systems, you must additionally specify ports, data types, error policies, record correlation, queues, and feedback state. Those details turn a visual diagram into an executable dataflow pipeline that can operate reliably.
