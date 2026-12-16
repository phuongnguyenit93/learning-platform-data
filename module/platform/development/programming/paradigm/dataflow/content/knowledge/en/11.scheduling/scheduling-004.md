# Parallel Execution of Independent Branches

In **dataflow** programming, a graph describes tasks and the data dependency relations between them. When a node has multiple output branches, some branches can execute simultaneously if they **do not require each other's results** and do not contend for state or resources in a way that alters the outcome. This capability is called **parallel execution of independent branches**.

For example, when generating an order quote, a system can check inventory and calculate sale prices from the same request. The two computations do not depend on each other and can start simultaneously; the final quote generation step only needs to wait for both results. This is a common **fork/join** pattern in dataflow graphs.

However, two data-independent branches do not automatically run at the same time: the scheduler also needs free workers, suitable resources, and concurrency-limiting policies. Conversely, if two branches share mutable state, depend on ordering, or compete for an exclusive resource, they need synchronization or appropriate scheduling.

This lesson belongs to the **Scheduling** chapter of the `DATAFLOW_PROGRAMMING` module. We will analyze dependency graphs, readiness conditions, fork/join, critical paths, executors/thread pools, resource contention, result ordering, failures, and cancellation, and then implement a small graph using Java `CompletableFuture`.

## Learning Objectives

After this lesson, you will be able to:

1. Identify truly independent branches in a data dependency graph.
2. Distinguish **concurrency** (multiple tasks making interleaved progress) from **parallelism** (multiple tasks literally executing at the same instant).
3. Explain how the scheduler identifies ready nodes and why a join node must wait for all dependencies.
4. Estimate completion time using the critical path and identify the slowest branch.
5. Select an executor and concurrency limits suitable for the workload type.
6. Handle ordering, shared state, errors, and cancellation when branches run concurrently.
7. Use `CompletableFuture` to express fork/join and understand its limitations when scaling to multi-element streams.

## 1. Dependency Graphs and Independent Branches

A task graph is commonly modeled as a DAG (*directed acyclic graph*) when there are no dependency cycles within the scope under consideration. Each node is a task; an edge `A → B` means `B` requires data or a result produced by `A`.

```mermaid
flowchart LR
    I["Quote request"] --> V["Validate input"]
    V --> S["Check inventory"]
    V --> P["Calculate price & discount"]
    S --> J["Combine results"]
    P --> J
    J --> O["Create quote"]
```

After `Validate input` completes, both `Check inventory` and `Calculate price & discount` have sufficient data to start. The two branches do not need each other's results, so they **can run in parallel**. The `Combine results` node depends on both branches and is only ready when both have completed normally and provided data according to the contract.

### Conditions for Two Branches to Be Considered Independent

Two branches `A` and `B` can safely run concurrently when the following relevant conditions hold:

- **No cross-data dependencies:** `A` does not need `B`'s output and vice versa.
- **Shared inputs are read safely:** if both read the same object, that data is immutable or properly synchronized.
- **No write conflicts:** the two branches do not update the same mutable state in an order-dependent way.
- **Resources are managed:** if sharing a connection pool, GPU, file, or API limit, concurrency does not exceed serving capacity.
- **Side effects have clear semantics:** concurrent execution does not alter business results or create unintended duplicate side effects.

Merely seeing two arrows leaving one node is not enough to conclude they are independent. For instance, two branches writing to a shared `total` variable without synchronization can lose updates; two branches calling an API limited to one request at a time may need a semaphore or queue.

### Dependencies Differ from Temporal Ordering

If `A` and `B` are independent, the graph does not require `A` to run before `B`. The scheduler may run `B` first, `A` first, or interleave them. What must be preserved are the real constraints in the graph: `J` must not run before receiving sufficient results from `A` and `B`.

Completion order can also differ from start order. The inventory branch might take 40 ms and the pricing branch 15 ms; the pricing branch finishes first even though they started together. If the final result requires both, `Join` must pair them as specified, regardless of which branch returns first.

## 2. Fork/Join and Readiness Conditions

**Fork** is the point where a workflow splits into multiple independent branches. **Join** is the point that coordinates results from multiple branches to continue processing. These are two logical structures, not necessarily tied to spawning threads or using a specific queue type.

```mermaid
flowchart TD
    A["Validated input"] --> F["Fork"]
    F --> B["Branch B: fetch inventory"]
    F --> C["Branch C: calculate price"]
    B --> J{"Both B and C finished?"}
    C --> J
    J -->|"Yes"| D["Join: create quote"]
    J -->|"No"| W["Wait for remaining dependency"]
```

In a dependency-based scheduler model, a node is typically considered **ready** when:

1. All mandatory dependencies have provided the required data or completion signals.
2. The node's business conditions are satisfied.

These two conditions describe **data-level executability**. Once ready, the node must still wait for the scheduler to allocate a worker and suitable resources; hence a ready node may still sit in a queue when workers are busy or concurrency limits are reached.

### What Does Join Wait For?

For the two branches `inventory` and `pricing`, join needs both results corresponding to the same quote request. When handling multiple concurrent requests, it must not arbitrarily combine the first result of one branch with the first result of the other. Each pair needs a correlation key such as `requestId` or must reside within the same future/composite structure that preserves the dependency relation.

If one branch fails, join must follow an error policy: fail the entire quote, use a fallback result if permitted by the contract, or return a partial state. **Do not treat "a branch has no result yet" as "the branch returned a default value"** if doing so changes business semantics.

## 3. Concurrency and Parallelism

These two terms are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple tasks making progress over the same time span; the runtime interleaves them | One thread alternating between two waiting I/O tasks. |
| **Parallelism** | Multiple tasks literally executing at the exact same time on different cores/processors | Two threads executing independent CPU calculations on two cores. |

A graph with two independent branches represents an **opportunity for concurrency**. True parallelism requires concurrent execution resources and a scheduler that distributes branches to those resources. If an executor has only one worker, the two branches may execute sequentially even with no dependency between them.

### DAG Width and Parallelism Limits

At any instant, the number of ready nodes creates a potential degree of parallelism. If there are 8 independent branches but only 4 workers, at most 4 branches can execute simultaneously on that executor. When one finishes, the worker can pick up the next waiting branch.

Parallelism is also constrained by:

- Number of cores and executor type.
- Dependencies between firings.
- Connection counts or external service quotas.
- Memory capacity and the number of tasks holding payloads.
- Concurrency safety of the called actors or libraries.

Increasing threads far beyond core count can help I/O-bound workloads because many threads wait on I/O; however, for CPU-bound workloads, too many threads can increase context switching and cache contention without improving throughput.

## 4. Critical Path and Completion Time

When there are multiple branches, total graph completion time is usually governed by the **longest dependency path** (*critical path*). For a simple fork/join with a preparation step, two independent branches, and a combine step:

\[
T_{parallel} \approx T_{prepare} + \max(T_A,T_B) + T_{join}
\]

If running the two branches sequentially:

\[
T_{sequential} \approx T_{prepare} + T_A + T_B + T_{join}
\]

Suppose input validation takes 10 ms, inventory check takes 40 ms, price calculation takes 15 ms, and quote creation takes 5 ms:

| Execution Mode | Estimated Time |
| --- | ---: |
| Sequential: validate → inventory → pricing → join | `10 + 40 + 15 + 5 = 70 ms` |
| Parallel: validate → (inventory ‖ pricing) → join | `10 + max(40, 15) + 5 = 55 ms` |

The speedup in this example is roughly `70 / 55 ≈ 1.27x`. Even though the branches are independent, the longer inventory branch dictates when join completes. Optimizing an already fast branch yields little gain; reducing the duration of the branch on the critical path typically has greater impact.

### Critical Path of a General DAG

In a multi-level DAG, the earliest time a node can start depends on the latest finish time of its dependencies:

\[
start(v)=\max_{u\in pred(v)} finish(u)
\]

\[
finish(v)=start(v)+duration(v)
\]

These formulas assume known node durations, ignore resource contention, and omit separate data transfer times. The path with the largest total duration from source to sink is the critical path. If edge transmission times are significant, communication cost should be added to the model.

### Why Is Actual Time Longer Than the Ideal Formula?

- **Queueing delay:** a node is ready but must wait for a worker.
- **Resource contention:** two branches share a connection pool, disk, or CPU.
- **Communication:** data must be serialized, copied, or transmitted over a network.
- **Synchronization:** joins, locks, and barriers add wait overhead.
- **Straggler:** a branch with high latency variance delays the join.

Thus, the critical path is a tool for reasoning and estimation, not a guaranteed SLA before runtime overheads are measured.

## 5. How Does the Scheduler Select Ready Branches?

A dependency-based scheduler typically maintains a set of ready nodes. When a node finishes, the scheduler updates downstream dependencies; any node whose dependencies are satisfied enters the ready queue.

```mermaid
flowchart TD
    A["A node completes"] --> B["Update dependency state"]
    B --> C{"Downstream node has all dependencies?"}
    C -->|"No"| D["Continue waiting"]
    C -->|"Yes"| E["Place into ready queue"]
    E --> F{"Worker and resources available?"}
    F -->|"No"| G["Queue / wait for resources"]
    F -->|"Yes"| H["Assign worker and execute"]
    H --> A
```

For static graphs, the scheduler can precompute part of the topological order and resource assignments. For graphs generated dynamically at runtime, the scheduler updates the ready set as new data arrives. Common policies include:

- **FIFO ready queue:** run ready nodes in the order they entered the queue.
- **Priority scheduling:** prioritize nodes with high deadlines, importance, or critical path length.
- **Work stealing:** idle workers pull work from other workers' queues to balance load.
- **Resource-aware scheduling:** select a node only when its required worker type or resources are ready.

A priority policy can reduce completion time for important graphs while starving other graphs if fairness is lacking. Work stealing helps balance workload volume but does not inherently solve bottlenecks at external services or shared state.

### Static vs. Dynamic Scheduling

| Scheduling Mode | Characteristics | Best Suited When |
| --- | --- | --- |
| **Static scheduling** | Order/processor assignment determined before execution | DAG and times/rates are relatively stable; embedded or signal processing environments. |
| **Dynamic scheduling** | Selects ready nodes based on runtime state | Branch latencies vary, data arrives dynamically, or load fluctuates. |
| **Hybrid** | Pre-schedules stable structure, adjusts at runtime | Familiar graph structure while resources/load still vary. |

Whichever mode is used, the scheduler must respect dependencies. A high priority does not allow running `Join` before all required inputs are available.

## 6. Choosing Executors and Managing Resources

In Java, `Executor` decouples **task submission** from **task execution**. `ExecutorService` additionally manages lifecycle and can bound worker counts. Choosing the right executor gives independent branches genuine opportunities to run concurrently without spawning excessive threads.

| Workload Type | Common Choice | Notes |
| --- | --- | --- |
| CPU-bound: compute, compress, encrypt | Pool sized near available core count | Adding more threads usually does not increase throughput once CPU is saturated. |
| I/O-bound: HTTP calls, DB reads, files | Dedicated bounded pool or async non-blocking model | Set timeouts, concurrency limits, and connection pool bounds. |
| Mixed CPU + I/O | Separate executors per resource type or use async APIs | Prevent blocking tasks from exhausting the pool meant for CPU steps. |
| Mixed high/low priority tasks | Pool or scheduler with explicit priority policy | Prevent starvation and control fairness. |

`Executors.newFixedThreadPool(n)` limits thread count but uses an unbounded waiting queue by default. If producers submit work faster than it is processed, the queue can grow large. For bursty loads, consider `ThreadPoolExecutor` with a bounded queue and an appropriate `RejectedExecutionHandler`, or limit *in-flight tasks* before submission.

### Do Not Let Blocking Branches Exhaust All Workers

A common mistake is submitting a task to a pool and calling `join()` inside that task on another future that needs the same pool. If all workers are blocked waiting on child futures that have not yet run, the system can suffer thread starvation or deadlock due to pool exhaustion.

Instead of blocking a worker to wait for a dependency, chain stages with `thenApply`, `thenCompose`, `thenCombine`, or suitable async APIs. If blocking APIs must be called, use a dedicated executor for blocking I/O and enforce resource limits.

### Avoid Sharing Mutable State Between Branches

Two independent branches should receive immutable inputs and return separate results. For example, do not let both `inventory` and `pricing` mutate a shared `HashMap` without synchronization. A safer pattern is:

```text
immutable input
   ├── branch A -> InventoryResult
   └── branch B -> PriceResult
                    |
                  join
                    |
             Quote (new value)
```

Join creates a new result from the two completed values. This reduces race conditions, simplifies testing, and makes retrying individual branches easier to control.

## 7. Implementing Fork/Join with `CompletableFuture`

`CompletableFuture` is well suited for representing an asynchronous computation returning a single result. We can submit two independent branches via `supplyAsync`, then combine them with `thenCombineAsync`.

```mermaid
flowchart LR
    I["OrderRequest"] --> A["supplyAsync: inventory"]
    I --> B["supplyAsync: pricing"]
    A --> J["thenCombineAsync"]
    B --> J
    J --> O["Quote"]
```

Complete Java 17 example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class IndependentBranchesDemo {
    record OrderRequest(String sku, int quantity) {}
    record InventoryResult(boolean available, int availableQuantity) {}
    record PriceResult(long unitPriceVnd, long discountVnd) {}
    record Quote(String sku, int quantity, long totalVnd) {}

    static InventoryResult checkInventory(OrderRequest request) {
        // Local computation example; in practice, this could call an inventory service.
        return new InventoryResult(true, 12);
    }

    static PriceResult calculatePrice(OrderRequest request) {
        // Price calculation example independent of inventory results.
        return new PriceResult(120_000L, 10_000L);
    }

    static Quote createQuote(OrderRequest request,
                             InventoryResult inventory,
                             PriceResult price) {
        if (!inventory.available() || inventory.availableQuantity() < request.quantity()) {
            throw new IllegalStateException("Insufficient inventory");
        }
        long gross = Math.multiplyExact((long) request.quantity(), price.unitPriceVnd());
        long total = Math.subtractExact(gross, price.discountVnd());
        if (total < 0) throw new IllegalStateException("Invalid discount");
        return new Quote(request.sku(), request.quantity(), total);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            OrderRequest request = new OrderRequest("SKU-42", 2);

            // Two tasks are submitted independently to a two-worker pool.
            CompletableFuture<InventoryResult> inventory =
                    CompletableFuture.supplyAsync(
                            () -> checkInventory(request), pool);
            CompletableFuture<PriceResult> pricing =
                    CompletableFuture.supplyAsync(
                            () -> calculatePrice(request), pool);

            // Join runs only when both futures complete normally.
            CompletableFuture<Quote> quote = inventory.thenCombineAsync(
                    pricing,
                    (stock, price) -> createQuote(request, stock, price),
                    pool);

            System.out.println(quote.join());
            // Quote[sku=SKU-42, quantity=2, totalVnd=230000]
        } finally {
            pool.shutdown();
        }
    }
}
```

In this example, `request` is an immutable record so both branches can safely read it concurrently. `supplyAsync` submits each computation to the executor; with two workers and no other contention, both branches can run simultaneously. `thenCombineAsync` receives both results and creates the quote. `join()` on the `main` thread waits for the final result without holding a pool worker to wait for the other branch.

### Common Combination APIs

| API | Role | When to Use |
| --- | --- | --- |
| `thenApply(fn)` | Transform the result of one future | Single input dependency, short synchronous transformation. |
| `thenApplyAsync(fn, executor)` | Transform result on the specified executor | Want to decouple the stage from the thread that completed the dependency. |
| `thenCompose(fn)` | Chain a future produced from the previous result, avoiding `Future<Future<T>>` | The next stage spawns another async operation. |
| `thenCombine(other, fn)` | Combine two independent results | Two-branch fork/join. |
| `thenCombineAsync(other, fn, executor)` | Combine two branches on the specified executor | Want control over where the join step executes. |
| `allOf(f1, f2, ...)` | Return a future that completes when all input futures complete | Multiple branches; collect individual values after the barrier finishes. |

`CompletableFuture.allOf(...)` returns `CompletableFuture<Void>`, and does not automatically gather results into a list. Once `allOf(...).join()` finishes, `join()` can be called on each future to extract its value; if one future completes exceptionally, the combined future also completes exceptionally. For two branches with different result types, `thenCombine` usually expresses the join contract more clearly.

## 8. Result Ordering When Branches Complete at Different Times

Parallel execution can make completion order differ from submission order. This is not an error if the contract allows results to be emitted as branches finish. However, if consumers require input ordering, the system must retain early results and wait for preceding ones.

Example: three requests are submitted in order `R1`, `R2`, `R3`, while completion order is `R2`, `R3`, `R1`:

```text
Submit:       R1 -------- R2 -------- R3
Complete:                  R2   R3          R1
Output order:  R1, R2, R3   (if order must be preserved)
Completion:    R2, R3, R1   (if emitted immediately upon completion)
```

If order is preserved, `R2` and `R3` must be buffered while waiting for `R1`. This is **head-of-line blocking**: one slow task can hold back faster results behind it. If out-of-order output is permitted, each result needs a `requestId` or sequence number so consumers correlate it correctly.

For two branches of the same request, correlation is typically handled by keeping both futures in the same `thenCombine` construct. For many independent requests, define an explicit output ordering policy: by input order, by completion time, or by business key.

## 9. Errors, Timeouts, Retries, and Cancellation

One branch can fail while the other has already finished or is still running. Join must have an explicit policy rather than waiting indefinitely by default or substituting missing data with default values.

| Scenario | Behavior to Understand | Possible Policies |
| --- | --- | --- |
| Both branches succeed | Join has sufficient data to build result | Proceed to downstream steps. |
| One branch completes with error | Combined future can fail; the other branch may still be running | Fail entire request, use defined fallback, or return partial result. |
| One branch is too slow | Join cannot complete yet | Timeout, deadline, or return pending status per contract. |
| Retry a branch | Operation may execute multiple times | Use idempotency keys if side effects exist. |
| Consumer cancels request | Result is no longer needed | Propagate cancellation where supported; release held resources. |

### Cancellation Does Not Automatically Stop Every Task

`CompletableFuture.cancel(...)` changes the future's state according to the API, but does not guarantee that the thread executing the computation immediately stops. Cancelling a combined future also does not automatically cancel all child futures or roll back already-executed side effects. If work must genuinely stop, tasks must cooperate with cancellation/interruption, check stop flags, and close appropriate resources.

### Retries and Idempotency

If the inventory branch only reads data, retrying is usually far less risky than retrying an inventory deduction or payment write branch. With side effects, the same request might be resent after a timeout even though the first attempt succeeded on the external system. Use `requestId`/idempotency keys, transactions, or deduplication mechanisms to prevent duplicate updates.

### Fallbacks Must Be Part of the Contract

For instance, if a promotional pricing service is temporarily unavailable, the system may fall back to list prices **only when business rules allow**. Do not turn every failure into `0`, `true`, or a default value just to make join complete; that masks errors and can lead to wrong decisions.

## 10. Scaling to Reactive Streams

`CompletableFuture<T>` represents a single asynchronous result. When processing a stream of many elements, `Publisher<T>` and `Subscriber<T>` from Reactive Streams/Java `Flow` provide a more suitable abstraction. Libraries like Reactor or RxJava supply operators to transform, combine, and parallelize elements; exact APIs and ordering semantics depend on the library.

When parallelizing across a stream, define:

- **Concurrency limit:** maximum number of elements/branches processed simultaneously.
- **Prefetch/buffer:** how many elements each stage may request ahead and hold.
- **Ordering:** merge results in input order or completion order.
- **Backpressure:** how `request(n)` propagates upstream and bounds delivered data.
- **Error policy:** whether one error cancels the whole stream, triggers a retry, or turns into an error data item.

`request(n)` expresses demand to receive at most `n` elements per protocol; it does not automatically ensure that internal operators have at most `n` running tasks. A parallel operator might prefetch or spawn multiple internal tasks, so library concurrency and buffer limits must be configured explicitly.

### Preserve Order or Prioritize Throughput?

| Strategy | Behavior | Trade-offs |
| --- | --- | --- |
| **Ordered merge** | Emits results in input order | May need to buffer fast results behind a slow element. |
| **Unordered merge** | Emits immediately as each branch completes | Better throughput/latency; consumer must correlate by key or accept arbitrary order. |
| **Bounded parallelism** | Bounds number of running tasks | Protects resources; some branches must wait their turn. |
| **Unbounded fan-out** | Spawns tasks for every element immediately | Can grow queues, memory, and pressure on downstream services. |

No single configuration fits every workload. For external APIs with quotas, small concurrency and clear timeouts are often more important than running as many branches as possible.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Running two branches in parallel with a hidden dependency | Reads unready data or causes race conditions | Map all dependencies and shared state before forking. |
| Sharing a mutable object between branches | Lost updates, inconsistent data | Use immutable inputs, separate outputs, and let join build a new value. |
| Spawning too many threads | Context switching, memory, and scheduler overhead | Use bounded executors suited to the workload. |
| Sharing one pool for all blocking tasks | Pool exhausts workers; other stages stall | Separate pools or use non-blocking APIs. |
| Calling `join()` inside a worker to wait for a future on the same pool | Thread starvation or deadlock | Connect dependencies using async combinators. |
| Assuming branches complete in submission order | Mismatched results or wrong output ordering | Use composite futures, request keys, or sequence numbers. |
| Retrying side effects without idempotency | Duplicate writes/charges/deductions | Use idempotency keys and bounded retry policies. |
| Leaving in-flight tasks unbounded | Queues and memory grow when producer outpaces consumer | Limit concurrency, queues, demand, and admission. |

## 12. Process for Designing and Testing Fork/Join

When introducing parallelism into a pipeline, follow this sequence:

1. **Draw the dependency graph:** identify inputs, branches, joins, and side effects.
2. **Prove independence:** check cross-dependencies, shared state, resource locks, and business ordering.
3. **Estimate critical path:** measure or estimate each branch duration; identify the slowest branch.
4. **Choose executors:** classify CPU-bound/I/O-bound, worker counts, queue capacities, and timeouts.
5. **Define join:** combining rules, ordering, fallbacks, error handling, and cancellation.
6. **Set load limits:** concurrency, in-flight tasks, buffers, connection pools, and external service quotas.
7. **Measure at runtime:** queue wait, task duration, branch skew, join wait, failure rate, and memory.

### Recommended Test Cases

- Two branches finishing nearly simultaneously.
- One fast branch, one slow branch; join completes only after the slow branch.
- One branch fails; verify combined outcome and behavior of the remaining branch.
- Both branches read input; verify input is not unintentionally mutated.
- Many concurrent requests; verify results are matched by the correct `requestId`.
- Pool runs out of workers or queue fills; verify admission/rejection policy.
- Consumer cancels request; verify tasks and resources react according to policy.
- Retry a branch with side effects; verify idempotency.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| `branch_task_duration_seconds{branch}` | Execution time per branch. |
| `branch_queue_wait_seconds{branch}` | Time a task is ready but has not been allocated a worker. |
| `join_wait_seconds` | Time join spends waiting for the final dependency. |
| `in_flight_tasks{executor}` | Number of running or pending tasks per metric definition. |
| `executor_queue_depth{executor}` | Number of tasks waiting in the executor queue. |
| `branch_failures_total{branch,reason}` | Failures by branch and normalized reason group. |

Keep labels within a finite value set such as executor name, branch name, and normalized error codes. Do not use `requestId` as a metric label because cardinality will grow with every request.

## 13. Self-Check Exercises

**Question 1.** A graph has two mutually independent branches, but the executor has only one worker. Can we say the two branches execute in true parallelism?

**Answer:** **No.** They are independent and can be scheduled without violating dependencies, but a single worker executes only one task at a time. This is an opportunity for concurrency, not true parallelism.

**Question 2.** Branch A takes 40 ms, branch B takes 15 ms; preparation takes 10 ms and join takes 5 ms. What is the ideal execution time when run in parallel?

**Answer:** `10 + max(40, 15) + 5 = 55 ms`, assuming enough workers and no significant contention/queueing.

**Question 3.** Why should join not pair the "first" results from two queues when multiple requests run concurrently?

**Answer:** The two branches may complete in different orders. Results must be matched by the same `requestId` or kept within the same future structure; pairing by arrival position can mix results from different requests.

**Question 4.** One `CompletableFuture` branch fails. Will `thenCombine` produce a quote from the successful result of the other branch?

**Answer:** Not by default. The combined future completes exceptionally if one dependency fails; fallbacks or partial results must be explicitly defined via appropriate error-handling stages.

**Question 5.** Why should `join()` not be called inside every worker of a fixed thread pool to wait for child futures running on that same pool?

**Answer:** If all workers block waiting for child futures that have no free worker to run on, the pool can experience starvation/deadlock. Chain dependencies via async combinators or separate executors for blocking tasks.

**Question 6.** A consumer calls `request(2)` in Reactive Streams. Can we conclude the entire pipeline has at most two active tasks?

**Answer:** **No.** `request(2)` limits item delivery demand per protocol, but operators can prefetch or maintain internal buffers/tasks. Check the concurrency and buffering configurations of each operator.

## Takeaways

- **Independent branches** do not depend on each other's results and have no state/resource conflicts that affect correctness.
- **Fork** creates opportunities to run multiple branches; **join** waits for all required dependencies per the data contract.
- **Concurrency differs from parallelism:** a graph may expose many ready tasks, while worker/core counts govern true simultaneous execution.
- **Critical path** and the slowest branch typically dominate fork/join completion time.
- **Executors and concurrency limits** protect CPUs, connection pools, queues, and memory; do not spawn unbounded tasks when downstream cannot keep up.
- **Ordering, errors, timeouts, retries, and cancellation** must be explicitly defined, especially when branches have side effects.
- `CompletableFuture` expresses dependencies among single async results; Reactive Streams fit multi-element streams with demand and backpressure, though each library has its own semantics.

When designing parallelism, start by proving **which branches are truly independent**, and only then choose schedulers and worker counts. A graph with sound dependencies, bounded resources, and clear join rules is far easier to test, benchmark, and operate.
