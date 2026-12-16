# Static Graphs and Runtime-Dynamic Graphs

In **dataflow programming**, each node of the graph represents a computation, operator, or task; each edge represents a data stream or dependency relationship that must be satisfied before a step can run. A critical system design question is: **is the graph structure predetermined, or can it change based on data generated while the program runs?**

These two choices directly affect how pipelines are built, parallel scheduling capability, backpressure, monitoring, testing, and failure recovery. This lesson belongs to the **Dataflow Graphs** chapter of the **DATAFLOW_PROGRAMMING** module, where we study how to represent dependencies as graphs and implement them with tools like `CompletableFuture` and Reactive Streams.

## 1. First, Distinguish Graph Structure from Graph Activity

Let the processing graph be `G = (V, E)`:

- `V` is the set of **vertices/nodes**: reading data, processing, transforming, joining, writing results.
- `E` is the set of **edges**: data-supply or dependency relationships between nodes.
- **Static graph:** the blueprint's set of nodes and edges is decided before the corresponding unit of work executes.
- **Dynamic graph:** nodes, edges, or concrete task instances are created or modified during execution according to data and runtime state.

In real systems, distinguish three kinds of change:

| Phenomenon | Does Processing Structure Change? | Example |
| --- | --- | --- |
| **Data flowing through the graph changes** | Not necessarily | Same pipeline receives 10 or 10,000 records |
| **Number of tasks/dependencies created in a run changes** | Yes, at the **per-run task graph** level | An order with 3 items spawns 3 check tasks; another with 50 items spawns 50 |
| **System modifies the running topology** | Yes, at the **processing graph** level | At runtime, inserts a filter operator and rewires edges between nodes |

In particular, a **streaming pipeline with a fixed topology** can still continuously receive new data, open many windows, create new keyed state, and evaluate conditional branches. Changes in *data*, *state*, or *firing count* **do not automatically mean** the pipeline topology is being modified.

## 2. Static Graphs: Steps and Dependencies Known Ahead of Time

Suppose a billing service always runs four steps: load order, load discount configuration, compute total price, and write invoice. The two loading steps can run concurrently, while computing total price requires results from both.

```mermaid
flowchart LR
    A[Load order] --> C[Compute total price]
    B[Load discount config] --> C
    C --> D[Write invoice]
```

Here, edges `A → C`, `B → C`, and `C → D` are predetermined. The data in A and B varies across orders, yet C still depends on those two sources. When A finishes while B is still running, C lacks enough data. Once both required results are ready, the scheduler can place C in the execution queue.

Characteristics of static graphs:

1. **Easy to inspect before execution:** you know which nodes exist, which branches can run concurrently, and which dependency path is the critical path.
2. **Easy to validate:** unwanted cycles, disconnected nodes, resource conflicts, and invalid edges can be detected at build time.
3. **Easy to optimize:** the runtime can plan partitioning, operator grouping, placement, reuse, and resource allocation ahead of time.
4. **Less flexible for variable step counts:** if a request needs a number of tasks unknown upfront, a fixed graph may have to wrap them inside an iterative operator or a component managing fan-out internally.

### Static graphs can still contain conditionals and loops

Do not equate "static" with "every node runs on every request". A graph may predefine `switch` branches, `filter` operators, or loop operators. Data determines which branch produces outputs, while **the set of possible operators** remains fixed ahead of time.

```mermaid
flowchart TD
    A[Receive transaction] --> B{Exceeds limit?}
    B -->|Yes| C[Route to extra check]
    B -->|No| D[Proceed directly to payment]
    C --> E[Complete]
    D --> E
```

The diagram contains both branches even though each transaction takes only one path. If a loop is modeled via a feedback edge in the graph, the topology can still remain static; the runtime needs initial token/state handling and exit rules to avoid circular waits or infinite loops.

## 3. Dynamic Graphs: Creating Nodes and Dependencies from Data

Suppose an order-processing request discovers its **item list** only after reading from storage. For each item, we must spawn an inventory check task. If the order requires extra verification, the system spawns an additional risk-check task. Result aggregation runs only after **every spawned task** completes successfully.

```mermaid
flowchart TD
    A[Load order] --> B[Read item list and check flag]
    B --> C1[Check item 1]
    B --> C2[Check item 2]
    B --> C3[Check item 3]
    B --> R[Check risk if required]
    C1 --> D[Aggregate results]
    C2 --> D
    C3 --> D
    R --> D
```

The diagram illustrates **one execution** with three items and risk checking enabled. Another run may omit node R and have 1, 20, or 100 item-check nodes. Those new nodes become known only after `Load order` returns data.

We can express the number of check tasks for request `r`:

\[
N(r) = |\operatorname{items}(r)| + \mathbf{1}_{\operatorname{needsRiskCheck}(r)}
\]

where `|items(r)|` is the item count and the indicator function equals 1 when risk checking is required. The **concrete task graph** depends on `r`'s data.

Typical execution flow:

1. Runtime starts a reading or discovery node.
2. That node's result determines which subsequent tasks must be created.
3. Runtime registers the new tasks and their dependency relationships.
4. Independent tasks can run concurrently if resources permit.
5. The aggregation node becomes ready only when the **actual task set for that run** reaches completion.

This pattern is common in web/link crawlers, directory-tree traversal, data-dependent query branching, task-spawning workflow engines, and processing variable-length item lists.

### Two meanings of "dynamic" to keep distinct

**Dynamic per execution:** the overall design allows task generation, yet each request after expansion yields its own concrete task DAG. This is often called a *dynamic task graph*, *dynamic fan-out/fan-in*, or *data-dependent DAG*.

**Modifying a live pipeline's topology while running:** operators or the runtime itself add/remove operators and rewire edges of an active processing graph. This may require pausing, migrating state, changing routing, and ensuring in-flight items are not lost. **Not every** runtime that supports dynamic task graphs supports live reconfiguration of a running streaming topology.

## 4. Comparing Static and Dynamic Graphs

| Criterion | Static Graph | Dynamic Graph |
| --- | --- | --- |
| When nodes/edges are determined | Before executing the workload | Partially created or altered during execution |
| Structural predictability | High; processing steps are known upfront | Depends on data, conditions, and task-generation rules |
| Scheduling | Can plan and optimize in advance | Scheduler must accept new tasks as they appear |
| Parallelism | Along known independent branches | Can scale parallel branches dynamically with data |
| Memory and resources | Usually easier to estimate | Requires bounds on fan-out, queues, and pending state |
| Monitoring and debugging | Easy to correlate with a fixed topology diagram | Must track both the **template** and runtime **instances** |
| Changing workflows | Typically redeploy graph or use pre-planned branches | Can adapt tasks to data, at added complexity |
| Suitable examples | Fixed ETL, Reactive Streams pipelines with predefined operators | Tree traversal, fan-out per item count, dynamic workflow steps |

Neither model is universally better. Choose based on what actually varies: **record count**, **execution count**, **task count within one request**, or **the pipeline structure itself**.

## 5. Implementing with `CompletableFuture` in Java

`CompletableFuture` expresses computations triggered when dependent results become ready. In a Java application, you can wire fixed steps with `thenCombine` and dynamically spawn data-dependent tasks with `thenCompose`, `supplyAsync`, and `allOf`.

The following Java 17 example contains both parts:

- **Static part:** `orderReady` and `customerReady` both feed into customer verification.
- **Dynamic part:** once `items` are known, spawn one task per item, plus a risk task if `riskCheckRequired = true`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class StaticAndDynamicGraphDemo {
    record Order(
        String id,
        String customerId,
        List<String> items,
        boolean riskCheckRequired
    ) {}

    record Customer(String id, String name) {}

    static String checkItem(String item) {
        // Replace with inventory/validation service calls in a real app.
        return "item:" + item + "=ok";
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            // Two input tasks of the static graph portion.
            CompletableFuture<Order> orderReady =
                CompletableFuture.supplyAsync(
                    () -> new Order(
                        "O-42", "C-7",
                        List.of("SKU-A", "SKU-B", "SKU-C"),
                        true
                    ),
                    executor
                );

            CompletableFuture<Customer> customerReady =
                CompletableFuture.supplyAsync(
                    () -> new Customer("C-7", "Mai"),
                    executor
                );

            // Dependency structure of this step is predetermined.
            CompletableFuture<String> verifiedCustomer =
                orderReady.thenCombine(customerReady, (order, customer) -> {
                    if (!order.customerId().equals(customer.id())) {
                        throw new IllegalArgumentException(
                            "Customer does not match order"
                        );
                    }
                    return "Order " + order.id()
                        + " belongs to customer " + customer.name();
                });

            // Task count is determined only after order contents are known.
            CompletableFuture<List<String>> checksReady =
                orderReady.thenCompose(order -> {
                    List<CompletableFuture<String>> checks = new ArrayList<>();

                    for (String item : order.items()) {
                        checks.add(CompletableFuture.supplyAsync(
                            () -> checkItem(item), executor
                        ));
                    }

                    if (order.riskCheckRequired()) {
                        checks.add(CompletableFuture.supplyAsync(
                            () -> "risk=ok", executor
                        ));
                    }

                    // allOf on an empty array also completes immediately.
                    CompletableFuture<Void> allChecks =
                        CompletableFuture.allOf(
                            checks.toArray(new CompletableFuture<?>[0])
                        );

                    // join is safe here because allChecks already succeeded.
                    return allChecks.thenApply(ignored ->
                        checks.stream()
                            .map(CompletableFuture::join)
                            .toList()
                    );
                });

            CompletableFuture<String> result =
                verifiedCustomer.thenCombine(checksReady,
                    (customerText, checks) ->
                        customerText + "; checks: "
                        + String.join(", ", checks)
                );

            System.out.println(result.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Output for the sample data (display order matches the task list order):

```text
Order O-42 belongs to customer Mai; checks: item:SKU-A=ok, item:SKU-B=ok, item:SKU-C=ok, risk=ok
```

**Reading the graph over time:** At startup, the program already knows `orderReady`, `customerReady`, and the fixed combining steps. Only once `orderReady` succeeds is the function passed to `thenCompose` invoked to create the check `CompletableFuture`s matching the data. `allOf` forms a synchronization point over the **generated task set**; once all succeed, `thenApply` collects results and `thenCombine` merges with customer verification.

If the item list shrinks to two items and risk checking is disabled, the dynamic part spawns only **two** check futures. We did not have to pre-declare a separate node for each list position.

**Caution:** `CompletableFuture` can model stages and dependencies created at runtime, yet it is not a distributed streaming topology manager. Task distribution, durable state, retries, or checkpoints must be handled separately if needed.

### Why not call `join()` inside the task-creation loop?

The following executes items nearly sequentially:

```java
for (String item : order.items()) {
    String result = CompletableFuture
        .supplyAsync(() -> checkItem(item), executor)
        .join(); // Blocks on each item before creating the next.
}
```

Create all required futures first, then use `allOf` as the synchronization barrier. This properly expresses **fan-out** (splitting tasks) and **fan-in** (aggregating results), allowing the runtime to exploit parallelism. In production code, also cap concurrent tasks so data-driven task growth does not exhaust threads, queues, or connections.

## 6. Connection to Reactive Streams, Pipelines, and Backpressure

Reactive Streams typically describes a **chain of operators with a known topology**:

```mermaid
flowchart LR
    A[Publisher] --> B[map]
    B --> C[filter]
    C --> D[Subscriber]
```

Events flow continuously; these operators can process millions of items without recreating the topology per item. **Backpressure** lets downstream advertise its consumption capacity via demand, controlling item flow in compliant systems.

A pipeline can also perform **data-driven fan-out** inside an operator: each item triggers an asynchronous process, and results merge back into the stream. Active work counts may fluctuate wildly while the high-level operator topology remains static. Hence, always clarify whether you are referring to the *operator graph* or the *concrete task graph*.

Another distinction: **backpressure does not automatically make unbounded internal task spawning safe**. If an order record has 1 million items and code immediately spawns 1 million futures, the subscriber requesting few final items does not throttle those 1 million sub-checks. You must simultaneously bound sub-call concurrency, buffer sizes, and queue capacity.

## 7. When the Graph Changes, Schedulers and State Must Keep Up

In a static graph, the scheduler knows the vertex set upfront and can precompute dependency order, group work, and plan resources. In a dynamic graph, the scheduler must also accept newly spawned tasks and track which nodes have sufficient data.

For example, when node A discovers 4 tasks B1–B4 and an aggregation node C:

```mermaid
flowchart TD
    A[Discover data A] --> B1[Task B1]
    A --> B2[Task B2]
    A --> B3[Task B3]
    A --> B4[Task B4]
    B1 --> C[Aggregate C]
    B2 --> C
    B3 --> C
    B4 --> C
```

Node C must know **the dependency set is closed** before concluding "all done". If the system allows A to add B5 after C has emitted a result, explicit rules are required: wait for a task-generation-complete signal, emit an updated result, or route to a subsequent processing group. **Counting completed tasks** is insufficient while new tasks can still be spawned.

In distributed systems, task spawning can span multiple machines and be affected by retries or dropped connections. Design must specify:

- **Stable identifiers:** each task carries `requestId`, `taskId`, or an appropriate key for tracking and deduplication.
- **State durability:** record tasks created, running, succeeded, and failed; define crash recovery.
- **Completion policy:** when no more subtasks can be generated; how failed branches affect the aggregator.
- **Resource bounds:** max parallel branches, queue limits, timeouts, and per-request quotas.
- **Observability:** tasks spawned per request, fan-out depth, dependency wait latency, and failed edges.

### What about graphs with cycles?

Many task graphs use DAGs to avoid cyclic dependencies. However, a stateful dataflow system may have intentional feedback loops—such as iterating until convergence. Both static and dynamic models must guarantee a starting condition and a stopping condition. A cycle where every node waits on another's output without an initial token or release rule can **deadlock**.

## 8. Choosing a Model for a Real Problem

Choose a **static graph** when processing steps and dependencies are known upfront, such as an ETL pipeline always running read → normalize → filter → write. Large or daily-varying data volumes are not by themselves a reason to switch to a dynamic topology.

Choose a **dynamic task graph** when task counts or dependencies become known only from runtime results, such as traversing a directory tree of unknown depth or spawning a check per item in a loaded set. There must be an explicit mechanism to close the task-generation phase.

Consider **live topology modification** only when requirements truly demand adding/removing operators and rerouting streams between them while active. In that case, graph versioning, state migration, and consistency matter just as much as adding the new node.

Guiding design questions:

1. What changes: **data values**, **task counts**, or **operator structure**?
2. When are all inputs to an aggregation node fully known?
3. Can task generation grow unboundedly; where are concurrency limits enforced?
4. If one branch fails, should other branches be cancelled, retried, skipped, or awaited?
5. Must dynamically created vertices and edges be persisted for failure recovery?
6. In streaming, how are downstream demand and backpressure propagated to spawned subtasks?

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating "more data" as "dynamic topology" | Choosing an unnecessarily complex system | Separate operator topology from processed item volume |
| Spawning unbounded tasks from an input list | Queue overflow, CPU/memory/connection exhaustion | Use concurrency limits, batching, and throttling |
| Firing the aggregator when current tasks finish while more are still being spawned | Missing results or premature emission | Emit an explicit **generation-complete** signal and use a proper barrier |
| Using `zip` to pair data related by key | Mismatched records on out-of-order arrival | Use keyed join, specify wait bounds and missing-item handling |
| Not persisting traces of runtime-spawned tasks | Hard to debug, retries cause duplicate work | Record task IDs, parent–child links, and execution state |
| Allowing edges that create infinite wait cycles | Deadlock or unfinishable workflows | Check for cycles; for intentional feedback, define initial tokens and stop rules |

## 10. Self-Practice

**Exercise 1.** An application has `Publisher → map → filter → Subscriber`. Today it processes 100 events; tomorrow it processes 2 million events. Is the graph dynamic?

*Suggested answer:* If operators and edges stay the same, it has a **static topology**. The item count and operator firing counts changed, not the pipeline structure.

**Exercise 2.** An order has an item count known only after querying a database. The system must validate each item and send an email once all checks pass. Which model fits?

*Suggested answer:* Use a dynamic task graph: load order → spawn `N` check tasks (for `N` items) → `allOf`/barrier → send email. Handle errors, timeouts, and cap `N` concurrent tasks.

**Exercise 3.** A can spawn B1, B2, ... at runtime. Node C received two results and began aggregating. What could go wrong?

*Suggested answer:* If A has not signaled that task generation finished, C may miss a late-created B3. You must know **when the branch set is closed** before deciding all branches are done.

**Exercise 4.** A running streaming pipeline must insert an encryption operator between `map` and `sink`. What kind of change is this?

*Suggested answer:* This is a **live pipeline topology change**, requiring framework support for upgrades/reconfiguration and state migration. It differs from spawning child futures to process a single item.

## Conclusion

A **static graph** knows its processing nodes and edges upfront; data and firing counts can vary continuously while topology stays fixed. A **dynamic task graph** adds nodes and dependencies based on data discovered at runtime. **Modifying topology while running** is a stronger requirement demanding routing and state management.

When building dataflow systems, identify the exact level where flexibility is needed, and then design firing rules, fan-out closure, scheduling, backpressure, and recovery accordingly. This distinction helps choose tools and complexity commensurate with the problem.
