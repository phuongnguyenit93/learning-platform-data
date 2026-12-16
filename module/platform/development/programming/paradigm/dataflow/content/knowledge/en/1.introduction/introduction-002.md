# Why Describe Dependencies Instead of Statement Order?

When writing programs, we often think sequentially: *do step A, then B, then C*. This view fits a truly sequential chain of tasks. But in many systems, certain steps **do not need to wait for one another**: they only need to wait for the input data they use. If we describe everything as a sequential list of statements, we can easily turn nonexistent constraints into unnecessary wait time.

**Dataflow programming** shifts the central question from "which statement runs next?" to "which task has enough data to run?". Dependencies are represented as processing nodes and data-carrying edges in a graph. Once a node receives all required inputs, the scheduler can execute it without waiting for other independent nodes.

This lesson belongs to the **Introduction** section of the `DATAFLOW_PROGRAMMING` module: the foundation for learning pipeline design, stream merging, scheduling, backpressure, distributed processing, and implementations with `CompletableFuture` or Reactive Streams.

## 1. One Problem, Two Ways to Describe It

Suppose an order-processing system needs to:

1. **A – Look up the customer** from the customer service.
2. **B – Check inventory** from the warehouse service.
3. **C – Decide order processing** based on the results of both A and B.
4. **D – Return the result** after C completes.

Written purely sequentially, we might picture it as:

```text
A: look up customer
B: check inventory
C: decide order processing from results of A and B
D: return result
```

This list forces B to wait for A, even though B does not use A's result. The real business constraint is only that **C must wait for A and B; D must wait for C**.

```mermaid
flowchart TD
    I["Order processing request"] --> A["A. Look up customer"]
    I --> B["B. Check inventory"]
    A --> C["C. Decide order processing"]
    B --> C
    C --> D["D. Return result"]
```

In the graph above, **there is no edge A → B or B → A**. Therefore, the system *is allowed* to run A and B concurrently, or in either order if resources are limited. C runs only once its required inputs are ready. That is the fundamental difference between describing a **total order** and describing a **partial order**.

Suppose A takes 120 ms, B takes 200 ms, and C takes 30 ms, ignoring D's duration:

| Approach | Execution path | Ideal duration |
|---|---|---:|
| Sequential | A → B → C | 120 + 200 + 30 = **350 ms** |
| Dependency-based | A and B can run in parallel → C | max(120, 200) + 30 = **230 ms** |

The 120 ms improvement is merely an example under the assumption that resources exist for concurrent execution and ignoring scheduling, communication, or resource contention overhead. **A dependency graph enables concurrency; it does not by itself guarantee that a program will run in parallel or faster.**

## 2. The Graph Answers Exactly "What Must Wait for What?"

A dataflow model can be described by a graph `G = (V, E)`, where:

- `V` is the set of **nodes**: transformations, queries, tasks, or processing stages.
- `E` is the set of **directed edges** indicating data or results passed from one node to another.
- A node can run only when the inputs **required for that execution** are ready, depending on the system's firing rules.

In the order example, we have `A → C`, `B → C`, `C → D`. Thus, both execution schedules `A, B, C, D` and `B, A, C, D` are valid. Adding an edge `A → B` creates an unnecessary constraint, reducing opportunities for concurrent execution.

Three concepts must be distinguished:

| Concept | Question to answer | Example |
|---|---|---|
| **Data dependency** | Which results does a task need as input? | C needs results from A and B |
| **Business ordering** | Must one side effect strictly occur before another? | Only send confirmation after payment succeeds |
| **Execution schedule** | Which threads, machines, and timestamps does the system actually use? | A and B run together on two threads; C runs afterward |

Dataflow makes data dependencies explicit, while business ordering must still be modeled with edges or an appropriate coordination mechanism. The scheduler is only free to choose **within the declared constraints**.

## 3. Why Is Dependency-Based Description Useful?

### 3.1. Exposing Independent Work and the Critical Path

When dependencies are explicit, we can identify what can run concurrently and what lies on the **critical path**. In the example above, if B is the longest branch, reducing B's duration directly improves overall latency; speeding up A from 120 down to 50 ms may not make the final result appear any sooner because C still has to wait for B.

This helps with profiling, resource allocation, optimization, and deciding which tasks should be cached or run close to the data source.

### 3.2. Separating Business Logic from Scheduling Mechanisms

The developer states "C depends on A and B." The runtime can choose to run A and B on different threads, on the same thread, or on different machines, as long as dependencies and program semantics are respected. As a result, the same logic can use different execution strategies as load or infrastructure changes.

This **does not mean** imperative programs cannot run concurrently. Imperative code still has `thread`, `async/await`, tasks, and queues. The difference is that dataflow treats **relationships between results** as the primary structure for composing programs.

### 3.3. Reusing and Composing Processing Steps

Each node can take well-defined inputs and return well-defined outputs. Pipelines like "receive event → normalize → validate → enrich → persist" are easier to compose, replace, or test step by step when inputs and outputs are transparent.

For distributed processing, the graph also lets you reason about where to place each task, how to transfer data between machines, and the parallelism of each branch. However, network speed, data transfer, and error handling can outweigh the benefits of concurrency.

### 3.4. Identifying Coordination and Backpressure Points Early

A multi-input node is a **join** point: it must know when it has enough data to proceed. A node emitting data to multiple branches is a **fan-out** point: you must check whether each branch can keep up with the input rate. When drawing the graph, these spots stand out clearly, helping you design buffers, concurrency limits, and backpressure early.

## 4. From Dependency Descriptions to Java `CompletableFuture`

`CompletableFuture` represents a value that will become available in the future and lets you chain transformations that depend on that value. The following self-contained Java example runs on Java 17 or higher:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowDemo {
    static String loadCustomer(String orderId) {
        pause(120); // Simulate service query
        return "Customer of " + orderId;
    }

    static int checkStock(String sku) {
        pause(200); // Simulate service query
        return 3;
    }

    static String decide(String customer, int quantity) {
        pause(30);
        return quantity > 0
                ? "Accept order for " + customer
                : "Reject: out of stock";
    }

    static void pause(long milliseconds) {
        try {
            Thread.sleep(milliseconds);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Task interrupted", e);
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> customer =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("DH-42"), executor);

            CompletableFuture<Integer> stock =
                    CompletableFuture.supplyAsync(
                            () -> checkStock("SP-01"), executor);

            // Decide only after both customer and stock have completed.
            CompletableFuture<String> decision =
                    customer.thenCombine(stock, DataflowDemo::decide);

            // Wait for the result at the final boundary of the example.
            System.out.println(decision.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Save the file as `DataflowDemo.java`, then run `javac DataflowDemo.java` and `java DataflowDemo`. The two tasks `loadCustomer` and `checkStock` are submitted to a two-thread executor; `thenCombine` represents the join point: `decide` receives both values only after both futures complete successfully. `join()` appears only at the boundary of the sample program to print the result, not between independent branches.

Compare with sequential style:

```java
String customer = loadCustomer("DH-42"); // Wait for A to finish
int stock = checkStock("SP-01");          // Only then do B
String decision = decide(customer, stock);
```

Both snippets describe the same business logic, but the `CompletableFuture` version allows A and B to execute concurrently. Important APIs to distinguish:

- `thenApply`: applies a **synchronous** transformation to the value already produced by a future.
- `thenCompose`: chains an operation that **returns another future**, avoiding nested `CompletableFuture<CompletableFuture<T>>`.
- `thenCombine`: combines **two independent futures** once both succeed.
- `allOf`: creates a completion barrier for multiple futures; you still need to extract individual values from the component futures if you want to use their results.
- `exceptionally`, `handle`, `whenComplete`: different ways to recover from, transform, or observe errors.

This is a **one-shot task/result-level dataflow** model. In real applications, do not spawn unbounded numbers of tasks, do not block threads with `join()` in the middle of a pipeline, and do not run blocking I/O unchecked on an executor meant for CPU work. A failure in an upstream future can cause the combined step to complete exceptionally; failure handling must be designed proactively.

## 5. When Data Is a Continuous Stream

In the order example, each future produces **one result**. However, a system receiving thousands of events per second must process a **sequence of results over time**:

```mermaid
flowchart LR
    S["Event source"] --> P["Parse"]
    P --> V["Validate"]
    V --> E["Enrich"]
    E --> K["Write data"]
```

Each data item passes through steps conditionally; different items may be processed in overlapping fashion. Two problems arise here that simply drawing dependency edges does not solve on its own:

**Stream joining and synchronization:** With two event sources, "enough data" can mean different things: joining by key, by timestamp, by time window, or taking only the latest item. Join rules and late-event policies must be clearly specified.

**Backpressure:** If a source generates 10,000 events/second while the write step only handles 2,000 events/second, queues will grow without throttling. The system must cap queued data, regulate emission rate, or apply a policy such as bounded buffering, dropping, or load shedding depending on business requirements. **Dataflow does not create backpressure automatically.**

Reactive Streams solves rate coordination via a protocol between `Publisher` and `Subscriber`: the receiver requests a number of elements via `request(n)`, and the sender honors that requested amount. Java's `java.util.concurrent.Flow` provides interfaces following this model. `CompletableFuture` is useful for coordinating single-shot results, whereas Reactive Streams fits continuous processing of many items and demand management.

## 6. Limitations Commonly Misunderstood

| Common misconception | Accurate understanding |
|---|---|
| "Having a graph means every step runs in parallel." | Only independent steps *can* run concurrently; the executor, resources, and scheduling policy determine what actually happens. |
| "Just expressing dependencies makes race conditions impossible." | Shared state, side effects, and shared resource access still require synchronization or immutable design. |
| "Dataflow is always faster than sequential execution." | Coordination, data transfer, task creation, and join overhead can outweigh the benefits, especially for very small steps. |
| "Processing graphs are always DAGs." | Finite pipelines are commonly described as DAGs; streaming systems can have feedback loops, state, or iteration and need their own semantics. |
| "Every event is always processed exactly once." | Processing/write guarantees depend on checkpoints, retries, idempotency, transactions, and the execution platform. |
| "Using `CompletableFuture` gives you backpressure." | Futures manage task results; they do not provide a demand protocol for multi-element streams. |

A particularly important counterexample: "charge money → record payment → send receipt." Even though all three steps may accept the same input data, they are bound by **business side effects**. You must not infer that their order can be swapped just because one step does not directly read the return variable of another. Such constraints must be made explicit, and you must handle cases where a step fails after an earlier step has already succeeded.

## 7. When Should You Model with Dependencies?

Prefer a dataflow perspective when work has independent branches, multiple result-combining steps, data pipelines, asynchronous tasks, or when scheduling strategies may need to change. It is particularly helpful for spotting work that can run concurrently and points requiring synchronization.

A very short, strictly linear processing sequence with a fixed order of side effects can be clearer as sequential statements. Both styles can coexist: **each dataflow node** can still contain imperative code, while **the overall graph** describes dependencies between nodes.

When designing a new flow, ask yourself:

1. Which step's output does this task **actually require**? What ordering is mandated by business rules?
2. If two steps are independent, can they run concurrently while preserving the same semantics?
3. When one branch is slow, fails, or is canceled, what should the remaining branches and the join task do?
4. How many tasks or items can be pending at once? What bounds are needed to prevent overload?
5. How should per-node latency, queue depth, in-flight task count, and the critical path be measured?

### Self-Check

**Scenario:** A pipeline has three steps: `X` reads a configuration file, `Y` fetches data from an API, and `Z` normalizes the API data using the configuration. There are no other side effects or hidden conditions.

- Which steps must `Z` wait for?
- Do `X` and `Y` need a dependency edge between them?
- If the API takes 800 ms and reading the configuration takes 10 ms, will optimizing the config read alone down to 1 ms significantly reduce final latency?

**Answer:** `Z` must wait for both `X` and `Y`; no edge is needed between `X` and `Y`; optimizing `X` usually will not significantly reduce total completion time because `Y` determines the critical path, assuming they run concurrently and other costs remain unchanged.

**Key takeaway:** Statement order tells *how we chose to run things*; a dependency graph tells *what we are required to wait for*. Accurately describing mandatory relationships preserves correctness while opening up options for scheduling, stream coordination, and system scaling.
