# Execution in Topological Order on a DAG

## 1. Why Schedule in Topological Order?

In **Dataflow Programming**, a program is represented by processing nodes and edges expressing data dependency relations. A node can only start when the results it needs are ready. When a graph has multiple independent branches, the system can execute them in parallel; however, every branch must still respect dependency relations.

For example, an order processing pipeline has these steps:

- Receive the order.
- Validate input data.
- Calculate pricing and check inventory independently.
- Combine both results to decide whether to confirm the order.

We can represent these relations with a **DAG (Directed Acyclic Graph)**. An edge `A → B` means B depends on the result of A; A must complete before B is allowed to run.

```mermaid
flowchart LR
    A["Receive order"] --> B["Validate"]
    B --> C["Calculate price"]
    B --> D["Check inventory"]
    C --> E["Create decision"]
    D --> E
```

A **topological order** is a linear ordering of vertices such that for every directed edge `u → v`, vertex `u` appears before `v`. For the graph above, one valid ordering is:

```text
Receive order → Validate → Calculate price → Check inventory → Create decision
```

Another equally valid ordering is:

```text
Receive order → Validate → Check inventory → Calculate price → Create decision
```

Both orderings preserve all dependency relations. Choosing a specific order affects sequential execution, yet **topological order does not force independent nodes to run one after another**. When a scheduler has multiple workers, price calculation and inventory checking can be launched concurrently once Validate finishes.

The goal of this lesson is to understand how to construct a topological order, validate a DAG, detect cycles, and use that order to coordinate safe execution.

## 2. DAGs and Conditions for Topological Order

A directed graph `G=(V,E)` consists of a vertex set `V` and an edge set `E`. In scheduling problems:

- **Vertex/node:** a task or processing step.
- **Directed edge:** dependency relation; edge `u → v` means v needs a result or completion condition from u.
- **Predecessor:** a node that must finish before another node.
- **Successor/dependent:** a node waiting for a result from another node.
- **In-degree:** number of incoming edges to a node. In Kahn's algorithm, this counter is decremented to reflect how many direct predecessors have not yet been removed from the graph.
- **Ready node:** an unexecuted node whose predecessors have all completed.

A graph is a **DAG** when there is no directed path starting at a vertex and returning to that same vertex. A DAG has no self-loops and no cycles longer than one edge.

A topological order exists only when the directed graph is acyclic. If there is a cycle `A → B → C → A`, we would require A to wait for C, B to wait for A, and C to wait for B; no node in the cycle can be the first step without additional feedback semantics or initial tokens.

### 2.1. Dependency Rules Must Point in the Right Direction

Edge direction is part of the contract. If task B needs data produced by A, the edge must be `A → B`. Reversing it to `B → A` would cause the scheduler to let A run too late or B run before data exists.

Example:

```mermaid
flowchart TB
    src["Read config"] --> parse["Parse config"]
    parse --> build["Build plan"]
    build --> run["Execute plan"]
```

In this graph, `build` cannot run before `parse`, and `run` cannot run before `build`. Edges must describe **true dependencies**, not just a desired sequence in a sample run.

### 2.2. A DAG Can Have Multiple Topological Orders

If two nodes have no dependency path between them, they can appear in different orders. In the order example, after Validate, Calculate price and Check inventory are both ready. Hence, there are at least two valid linear orderings.

Topological order is **not unique in most graphs**. If an application needs deterministic results for logging, snapshot testing, or reproducible scheduling, it can pick a tie-breaker rule such as lexicographical order by ID or priority. Tie-breaking only decides among concurrently ready nodes; it must never violate dependency edges.

## 3. Kahn's Algorithm: Ordering by In-Degree

Kahn's algorithm constructs a topological order by repeatedly picking a node with in-degree 0:

1. Compute the **in-degree** of every node.
2. Place all nodes with in-degree 0 into the ready queue.
3. Remove a node from the queue and append it to the result.
4. For each outgoing edge from that node to its successors, decrement the successor's in-degree by 1.
5. When a successor's in-degree becomes 0, enqueue it.
6. Repeat until the queue is empty.
7. If the number of nodes in the result equals the total number of nodes, we have a topological order. If unvisited nodes remain, the graph contains a cycle or is blocked by a cycle.

```mermaid
flowchart TD
    A["Compute in-degree for all nodes"] --> B["Enqueue nodes with in-degree = 0 into ready"]
    B --> C{"Ready has nodes?"}
    C -->|"Yes"| D["Dequeue a node u"]
    D --> E["Append u to order"]
    E --> F["Decrement in-degree of u's successors"]
    F --> G["Enqueue any successor reaching 0 into ready"]
    G --> C
    C -->|"No"| H{"Dequeued all |V| nodes?"}
    H -->|"Yes"| I["Return topological order"]
    H -->|"No"| J["Detect cycle / blocked nodes"]
```

### 3.1. In-Degree Calculation Example

Consider the graph:

```mermaid
flowchart LR
    A["A"] --> C["C"]
    B["B"] --> C
    B --> D["D"]
    C --> E["E"]
    D --> E
```

Initially:

| Node | Predecessors | In-degree |
| --- | --- | ---: |
| A | None | 0 |
| B | None | 0 |
| C | A, B | 2 |
| D | B | 1 |
| E | C, D | 2 |

Initial ready set is `{A, B}`. Pick A:

- Append A to the result.
- Decrement C's in-degree from 2 to 1.
- Ready still has B.

Pick B:

- Append B to the result.
- Decrement C's in-degree from 1 to 0, enqueue C into ready.
- Decrement D's in-degree from 1 to 0, enqueue D into ready.

Next we can pick C then D, or D then C. Once both are processed, E reaches in-degree 0 and is picked last. Two valid results are:

```text
A, B, C, D, E
B, A, D, C, E
```

Other orderings may appear depending on queue structure and tie-breaking, but A/B must always precede C, B must precede D, and C/D must precede E.

### 3.2. In-Degree Counts Direct Dependencies, Not Indirect Ones

If there is a path `A → B → C`, C indirectly depends on A, yet C's in-degree only counts the direct edge `B → C`. When B finishes, C can become ready because A's result has propagated through B according to the graph.

There is no need to add an extra edge `A → C` if that dependency is already guaranteed via the path A→B→C. Adding transitive edges does not invalidate topological order, but it can clutter the graph and force the scheduler to track redundant constraints.

## 4. Why Is Kahn's Algorithm Correct?

The algorithm relies on an observation: **every non-empty finite DAG has at least one node with in-degree 0**.

If every node had at least one incoming edge, we could start from any node and repeatedly follow an incoming edge backward to a predecessor. Because the graph is finite, sooner or later we would revisit a previously visited node, forming a cycle. That contradicts the assumption that the graph is a DAG. Thus, at least one node without predecessors must exist.

When selecting a node `u` with in-degree 0:

- There are no incoming edges from any unprocessed node into u.
- Therefore, placing u at the front of the remaining order violates no dependency edge.
- Removing u and its outgoing edges is equivalent to removing a source node from the graph.
- The remaining graph is still a DAG.

Repeating this argument, each node added to the result appears after all of its predecessors. If all nodes are eventually removed, the result is a topological order.

If the algorithm stops when ready is empty while nodes still remain, every remaining node has at least one unremoved predecessor. Tracing predecessors backward inside the remaining set will uncover a cycle. Some stuck nodes may simply be **descendants of a cycle**, not directly inside the cycle itself; keep this in mind when inspecting the remaining node list.

## 5. Complexity and Data Structures

With an *adjacency list*, each node is enqueued and dequeued at most once; each edge is examined when decrementing a successor's in-degree.

| Operation | Cost |
| --- | --- |
| Initialize in-degrees | `O(V)` |
| Enqueue source nodes | `O(V)` total |
| Process all edges | `O(E)` |
| Enqueue/dequeue on FIFO queue | `O(1)` per operation |
| Total time for Kahn with FIFO queue | **`O(V + E)`** |
| Memory for adjacency list, in-degree, queue, and result | **`O(V + E)`** |

Where `V` is the number of nodes and `E` is the number of edges.

If using a **priority queue** to always pick the node with the smallest ID, enqueue/dequeue operations cost `O(log V)`; total time is typically `O(E + V log V)`. This makes output order more stable when the graph and IDs are unchanged, at the cost of sorting overhead.

For very large graphs, an adjacency list is generally more space-efficient than an `O(V²)` adjacency matrix, especially when each node depends on only a few others.

## 6. DFS Algorithm: Another Way to Find Topological Order

We can use **Depth-First Search (DFS)** with three states:

- **WHITE / unvisited:** node has not yet been explored.
- **GRAY / on recursion stack:** node is on the current DFS path.
- **BLACK / finished:** all successors of the node have been visited.

When DFS traverses from u to v:

- If v is WHITE, continue DFS(v).
- If v is GRAY, edge u→v is a back edge and detects a cycle.
- If v is BLACK, that branch has already been processed.

After visiting all successors of u, prepend u (or append u to a completion list and reverse the list) to obtain the topological order.

```mermaid
flowchart TD
    A["DFS(u)"] --> B["Iterate over each successor v"]
    B --> C{"Color of v?"}
    C -->|"WHITE"| D["DFS(v)"]
    C -->|"GRAY"| E["Cycle detected"]
    C -->|"BLACK"| F["Skip already processed edge"]
    D --> G["Finished visiting successors"]
    F --> G
    G --> H["Append u to completion list"]
```

DFS also has `O(V+E)` complexity with an adjacency list. Its advantage is ease of extension to extract a concrete cycle via the stack and parent pointers. Its drawback is that recursive implementations can overflow the call stack on deep graphs; an explicit stack can avoid call-stack limits.

Kahn's algorithm is convenient when maintaining a set of currently ready nodes and scheduling incrementally. DFS is convenient when deep traversal, back-edge detection, or finish-time ordering is desired.

## 7. Topological Order and Parallel Execution Are Two Separate Steps

A topological list is **one valid linear order**, but a scheduler can exploit multiple concurrently ready nodes to run them in parallel.

Example:

```mermaid
flowchart TB
    A["A: Receive order"] --> B["B: Validate"]
    B --> C["C: Calculate price"]
    B --> D["D: Check inventory"]
    C --> E["E: Aggregate"]
    D --> E
```

A sequential schedule might be:

```text
A → B → C → D → E
```

A parallel schedule might be:

```text
Time 1: A
Time 2: B
Time 3: C and D run concurrently
Time 4: E after both C and D complete
```

After B completes, both C and D have in-degree 0 in the remaining graph. The scheduler can submit both to an executor. When C completes, E must still wait for D; only when both incoming edges of E are satisfied does E run.

### 7.1. Ready Queue Model in a Scheduler

A Kahn-based scheduler can run a loop:

1. Maintain a ready set of unstarted nodes whose predecessors have all completed.
2. Select one or more nodes according to resource limits and priority policy.
3. Submit selected nodes to workers/executors.
4. When a node completes successfully, decrement the unfinished predecessor count of each successor.
5. Enqueue successors whose counter reaches 0 into ready.
6. Continue until all terminal nodes complete or the graph fails/stalls.

With parallel execution, **do not decrement in-degree merely because a task was submitted**. Decrement only when the dependency reaches the completion state required by downstream, usually successful completion. If a task fails, policy may mark successors failed, retry the predecessor, or provide a fallback; errors must not be treated as success if the result is invalid.

### 7.2. Parallelism by Levels

We can partition a graph into layers (*levels*): nodes with no predecessors belong to level 0; the level of any other node equals 1 plus the maximum level among its predecessors. Nodes at the same level have no dependency path between them and can be considered for parallel execution.

```mermaid
flowchart TB
    subgraph L0["Level 0"]
        A["A"]
        B["B"]
    end
    subgraph L1["Level 1"]
        C["C"]
        D["D"]
    end
    subgraph L2["Level 2"]
        E["E"]
    end
    A --> C
    B --> C
    B --> D
    C --> E
    D --> E
```

Nodes within the same level have no dependency relations with one another under this layering, so they can run in parallel if resources and side effects permit. However, **level scheduling** may wait for an entire level to finish before advancing to the next level, even though a node in a later level might already have all its predecessors satisfied earlier. A flexible ready-queue scheduler typically exploits those opportunities better.

## 8. Graphs with Cycles: Detection and Handling

A graph with a cycle has no total topological order. Example:

```mermaid
flowchart LR
    A["A: Read state"] --> B["B: Compute next step"]
    B --> C["C: Check convergence"]
    C -->|"not converged"| A
    C -->|"converged"| D["D: Emit result"]
```

This is an iterative algorithm with feedback. If edge C→A is represented as a normal dependency, the graph is no longer a DAG. We need an explicit loop model:

- Define iterations or supersteps.
- Distinguish current-round data from next-round data.
- Provide initial state or initial tokens if the model requires them.
- Advance to a new round only after the previous round's completion condition is met.
- Have a stopping condition and iteration limit.

Another option is to **unroll** a fixed number of iterations into node copies tagged with iteration numbers:

```text
A_0 → B_0 → C_0 → A_1 → B_1 → C_1 → A_2 → ...
```

A finitely unrolled graph can be a DAG, though the node count grows with the number of expanded iterations. If the loop is unbounded, the full finite graph cannot be constructed upfront.

### 8.1. Are All Nodes Remaining After Kahn Inside the Cycle?

No. Consider:

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> A
    B --> C["C: depends on cycle"]
    X["X: independent"]
```

Kahn's algorithm dequeues X, while A, B, and C remain. Only A and B lie in the cycle; C is a blocked descendant waiting on B. Therefore, the remaining node list is **the set of nodes that could not be eliminated by Kahn's procedure**, comprising nodes in cycles and nodes depending on them.

To pinpoint the exact cycle, run DFS on the remaining subgraph or use strongly connected components (SCC). An SCC with more than one node, or a single-node SCC with a self-loop, is a component containing a cycle.

## 9. Error Handling During DAG Execution

Topological order only describes **dependency conditions**; it does not prescribe policy when a task fails.

Suppose A produces input data for B and C; D needs both B and C:

```mermaid
flowchart LR
    A["A"] --> B["B"]
    A --> C["C"]
    B --> D["D"]
    C --> D
```

If B fails:

- C can continue because C's dependency remains valid.
- D cannot run under a contract requiring both B and C to succeed.
- We can retry B, mark D failed, or provide a fallback for B if business logic allows.

If C fails while B succeeds, the same principles apply. A good scheduler distinguishes task states:

| Task State | Meaning | Effect on Successors |
| --- | --- | --- |
| **PENDING** | Not yet eligible to run. | Continue waiting for predecessors. |
| **READY** | All mandatory dependencies completed. | Can be scheduled. |
| **RUNNING** | Currently executing. | Not yet treated as a completed dependency. |
| **SUCCEEDED** | Completed successfully. | Can release corresponding dependencies. |
| **FAILED** | Failed. | Successors need retry, fallback, or transition to failed/skipped. |
| **CANCELLED** | Cancelled by policy. | Successors need explicit cancellation or skip rules. |
| **SKIPPED** | Not run due to condition or dependency. | Must define whether it counts as a valid result. |

### 9.1. Fail-Fast vs. Continuing Independent Branches

In a DAG, an error in one branch does not necessarily require cancelling the whole graph. If B fails while C is independent of B after A, C can continue to collect results or complete other work. However, if the goal is a single combined result, the scheduler may choose fail-fast and cancel remaining work.

Business-dependent policies:

- **Fail-fast:** stop the graph when a mandatory dependency fails.
- **Continue independent branches:** let unaffected branches proceed.
- **Fallback:** produce a substitute result with a clear type and meaning.
- **Retry:** rerun the task if the operation can be safely repeated or is idempotent.
- **Compensation:** if side effects already occurred, run compensating actions per business workflow.

### 9.2. Cancellation Does Not Automatically Stop Background Work

Cancelling a future or marking a task cancelled does not necessarily stop in-flight I/O, database queries, or already-sent API calls. Tasks need their own cancellation mechanisms and must release resources. If the graph is rerun, idempotency keys or checkpoints are needed to avoid duplicating side effects.

## 10. Java 17 Example: Topological Sort and DAG Execution

The following example models an order pipeline:

- `receive` receives the order.
- `validate` checks input and depends on `receive`.
- `price` and `stock` both depend on `validate` and can run concurrently.
- `quote` depends on both `price` and `stock`.

The program performs two separate steps:

1. Uses Kahn's algorithm with a priority queue to find a deterministic topological order.
2. Creates a `CompletableFuture` for each task in that order; each future starts only after all predecessor futures complete.

**Java 17+** code, which can be saved as `DagTopologicalExecutionDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

public class DagTopologicalExecutionDemo {
    record Task(
            String id,
            List<String> dependencies,
            Function<Map<String, String>, String> action) {
        Task {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(dependencies, "dependencies");
            Objects.requireNonNull(action, "action");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Blank task id");
            }
            dependencies = List.copyOf(dependencies);
        }
    }

    static List<String> topologicalOrder(Map<String, Task> tasks) {
        Map<String, Integer> indegree = new HashMap<>();
        Map<String, List<String>> dependents = new HashMap<>();

        for (Map.Entry<String, Task> entry : tasks.entrySet()) {
            String id = entry.getKey();
            Task task = entry.getValue();
            if (!id.equals(task.id())) {
                throw new IllegalArgumentException(
                        "Map key does not match task id: " + id);
            }
            indegree.put(id, 0);
            dependents.put(id, new ArrayList<>());
        }

        for (Task task : tasks.values()) {
            Set<String> unique = new HashSet<>();
            for (String dependency : task.dependencies()) {
                if (!tasks.containsKey(dependency)) {
                    throw new IllegalArgumentException(
                            "Unknown dependency: " + dependency);
                }
                if (!unique.add(dependency)) {
                    throw new IllegalArgumentException(
                            "Duplicate dependency " + dependency
                                    + " for " + task.id());
                }
                indegree.merge(task.id(), 1, Integer::sum);
                dependents.get(dependency).add(task.id());
            }
        }

        // PriorityQueue produces a deterministic result by ID when multiple nodes are ready.
        PriorityQueue<String> ready = new PriorityQueue<>();
        indegree.forEach((id, degree) -> {
            if (degree == 0) {
                ready.add(id);
            }
        });

        List<String> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            String current = ready.remove();
            order.add(current);

            for (String next : dependents.get(current)) {
                int remaining = indegree.merge(next, -1, Integer::sum);
                if (remaining == 0) {
                    ready.add(next);
                }
            }
        }

        if (order.size() != tasks.size()) {
            List<String> blocked = indegree.entrySet().stream()
                    .filter(entry -> entry.getValue() > 0)
                    .map(Map.Entry::getKey)
                    .sorted()
                    .toList();
            throw new IllegalStateException(
                    "Cycle or cycle-blocked tasks: " + blocked);
        }
        return List.copyOf(order);
    }

    static Map<String, CompletableFuture<String>> execute(
            Map<String, Task> tasks,
            List<String> order,
            ExecutorService executor) {
        Map<String, CompletableFuture<String>> futures =
                new ConcurrentHashMap<>();

        for (String id : order) {
            Task task = tasks.get(id);
            CompletableFuture<?>[] prerequisites =
                    task.dependencies().stream()
                            .map(futures::get)
                            .toArray(CompletableFuture[]::new);

            CompletableFuture<String> result =
                    CompletableFuture.allOf(prerequisites)
                            .thenApplyAsync(ignored -> {
                                Map<String, String> inputs =
                                        new LinkedHashMap<>();
                                for (String dependency : task.dependencies()) {
                                    inputs.put(
                                            dependency,
                                            futures.get(dependency).join());
                                }
                                return task.action().apply(Map.copyOf(inputs));
                            }, executor);
            futures.put(id, result);
        }
        return futures;
    }

    public static void main(String[] args) throws Exception {
        Map<String, Task> tasks = new LinkedHashMap<>();
        tasks.put("receive", new Task(
                "receive", List.of(),
                ignored -> "order-101"));
        tasks.put("validate", new Task(
                "validate", List.of("receive"),
                input -> input.get("receive") + ":valid"));
        tasks.put("price", new Task(
                "price", List.of("validate"),
                input -> input.get("validate") + ":price=100"));
        tasks.put("stock", new Task(
                "stock", List.of("validate"),
                input -> input.get("validate") + ":available"));
        tasks.put("quote", new Task(
                "quote", List.of("price", "stock"),
                input -> input.get("price") + "|" + input.get("stock")));

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            List<String> order = topologicalOrder(tasks);
            Map<String, CompletableFuture<String>> results =
                    execute(tasks, order, pool);

            CompletableFuture.allOf(
                    results.values().toArray(CompletableFuture[]::new))
                    .get(5, TimeUnit.SECONDS);

            System.out.println("topological order = " + order);
            for (String id : order) {
                System.out.println(id + " -> " + results.get(id).join());
            }
        } finally {
            pool.shutdown();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

A possible output is:

```text
topological order = [receive, validate, price, stock, quote]
receive -> order-101
validate -> order-101:valid
price -> order-101:valid:price=100
stock -> order-101:valid:available
quote -> order-101:valid:price=100|order-101:valid:available
```

The priority queue selects IDs in lexicographical order when multiple nodes are ready, so the example yields a stable order. With a FIFO queue, another valid order may appear.

### 10.1. Why Can the Two Branches Run Concurrently?

In the loop creating futures:

- The `receive` future has no dependencies so it can start immediately.
- The `validate` future waits for `receive`.
- Both `price` and `stock` futures wait for `validate`. When validate completes, both callbacks are submitted to the executor; they can run on two different workers.
- The `quote` future waits for both `price` and `stock` via `allOf`.

The topological list guarantees that predecessor futures have already been created before a dependent future is constructed. `allOf` ensures the task action runs only when prerequisite futures have completed normally.

**Note on errors:** if a prerequisite completes exceptionally, the dependent task's `allOf` also completes exceptionally and the dependent action does not run. Independent branches can proceed; this example does not implement retry, fallback, or propagated cancellation. In a real system, error policies and concurrency limits must be clearly defined.

`get(5, TimeUnit.SECONDS)` only bounds how long `main` waits for the whole graph; a timeout does not automatically stop running tasks. To cancel background work, cancellation must be propagated to tasks and the I/O APIs they use.

**Note on resources:** the example uses a fixed-size thread pool. Topological order does not automatically limit concurrent tasks, guarantee deadlines, or make side effects idempotent. A production scheduler also needs bounded queues, timeouts, metrics, cancellation, and recovery mechanisms.

## 11. Does Topological Order Optimize Completion Time?

Not necessarily. Multiple orders can satisfy dependencies yet have different completion times when resources are limited. If tasks have varying durations, the scheduler may need to prioritize tasks on the **critical path**.

With each task duration `w(v)`, total work is:

\[
W=\sum_{v\in V} w(v).
\]

The critical path length is the sum of durations along the longest dependency path:

\[
L_{\text{critical}}
=\max_{\text{path }P}\sum_{v\in P}w(v).
\]

On `P` identical workers, completion time cannot be less than:

\[
T_P \ge \max\left(\frac{W}{P},L_{\text{critical}}\right).
\]

This is an ideal lower bound; scheduling overhead, data transfer, locks, and resource contention can make actual time larger.

For example, a graph has branch A→C→E taking 20 seconds and branch B→D→E taking 8 seconds. Even if B/D run very early, E must still wait for the longer A/C branch. Prioritizing tasks on the critical path can help reduce overall wait time.

Some scheduler policies:

| Policy | How Ready Tasks Are Selected | When Useful |
| --- | --- | --- |
| FIFO | Task entering ready earliest is chosen first. | Simple, predictable. |
| Priority | Choose tasks with high business priority. | Different deadlines or SLAs exist. |
| Critical-path first | Prioritize tasks with a long remaining critical path. | Optimize makespan across multiple workers. |
| Shortest task first | Prioritize tasks with short estimated duration. | Increase early task completions, reduce some waiting. |
| Resource-aware | Choose tasks matching available CPU, memory, GPU, or data locality. | Heterogeneous resource systems. |

Every policy must select from the set of **ready tasks**. A task missing dependencies must not be prioritized just because it has a high priority score.

## 12. Dynamic DAGs and Modifying the Graph at Runtime

In dynamic dataflow, a graph can be expanded based on data. For instance, a task reads a manifest and spawns one task per file. In that case, the initial graph does not contain all vertices and edges yet.

There are two common implementation approaches:

- **Freeze the graph before execution:** finish creating all tasks/edges first, then compute the topological order. This is simple and easy to check for cycles.
- **Expand the graph during execution:** the scheduler adds nodes and dependencies on events; it must maintain in-degree state and ensure added edges do not create cycles.

If an edge `u → v` is added after v has already started running, the new dependency cannot be enforced retroactively in the already-started order. The runtime must reject the change, create a new activation/graph version, or use a special synchronization protocol.

When the graph mutates, clarify:

1. Which graph version or activation does the new node belong to?
2. Which predecessors must complete before the new node is ready?
3. Can edges be added to an already completed or running node?
4. How are cycles caused by new edges detected?
5. When is the graph considered closed so no more nodes will be added?

For graphs dynamically created per activation, tags/correlation IDs help distinguish graph instances. A child activation must not accidentally depend on a same-named node from a different run.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reversing dependency edge direction | Successors may run before data is ready. | Standardize on `predecessor → dependent`. |
| Skipping cycle checks | Kahn fails to collect all nodes or DFS hits a back edge. | Validate the DAG before execution. |
| Treating remaining nodes as all cycle nodes | Misleading root-cause report; may include blocked descendants. | Run DFS/SCC on the remaining subgraph to locate actual cycles. |
| Decrementing in-degree when a task is submitted | Successors run before the predecessor finishes. | Release dependencies only when the predecessor reaches a valid terminal state per contract. |
| Treating topological order as an optimal parallel schedule | Misses independent branches or uses resources inefficiently. | Maintain a ready queue and resource scheduling policies. |
| Assuming topological order is unique | Tests rely on an unguaranteed ordering. | Verify dependency relations; use explicit tie-breaking if determinism is needed. |
| Cancelling a task without handling successors | The graph may wait indefinitely. | Define failure propagation, fallback, skip, or retry. |
| Adding a dependency to an already-running node | Violates executed order. | Freeze the graph or use a new version/activation. |
| Running all ready tasks without bounds | Executor, memory, or external services overload. | Bounded concurrency, admission control, and backpressure. |

## 14. Topological Scheduling Workflow

### Step 1 — Describe Tasks and Outputs

List each task, input, output, and completion condition. A task must have a stable identifier within the graph/activation scope so edges reference it accurately.

### Step 2 — Draw Edges from Data Relations

For every output used by another task, add an edge from producer to consumer. Do not add edges merely to force an ordering when no real dependency exists; that can unnecessarily restrict parallelism.

### Step 3 — Verify the Graph Is a DAG

Use Kahn's algorithm or DFS to find a topological order. If not all nodes are collected, report a graph error and locate the cycle/SCC. Do not start tasks that can produce side effects before validating the graph if the entire graph must be valid.

### Step 4 — Choose Tie-Breaker and Ready Policy

FIFO, priority queues, or critical-path scores can all be used. Tie-breaking must be deterministic if reproducible order is needed in tests or audits.

### Step 5 — Execute and Update Dependency State

Submit only ready tasks. When a task completes successfully, update its successors; if it fails, apply retry/fallback/fail-fast/continue per contract.

### Step 6 — Bound Resources

Configure max concurrent tasks, queue capacity, timeouts, memory limits, and external service quotas. If no workers are available, keep tasks in the ready state instead of spawning unbounded futures.

### Step 7 — Observe and Recover

Record task ID, graph/activation ID, ready/start/end timestamps, state, and dependencies. On restart, use checkpoints or persisted state to know which tasks have finished and which can be safely rerun.

## 15. Self-Assessment Exercises

**Exercise A — Find Topological Order.** Given a graph with edges:

```text
A -> C
B -> C
B -> D
C -> E
D -> E
```

Find a topological order and explain why E must come after C and D.

**Hint:** `A, B, C, D, E` or `B, A, D, C, E` are both valid. E has two direct predecessors so it is only ready after both C and D complete.

**Exercise B — Cycle Detection.** Add edge `E → B` to the graph in Exercise A. Does the graph still have a topological order?

**Hint:** No. There is a cycle `B → C → E → B` (and also cycle B→D→E→B).

**Exercise C — Distinguish Blocked Nodes.** A graph has `A → B`, `B → A`, and `B → C`; add an independent node X. Which node does Kahn collect? Which nodes are actually in the cycle?

**Hint:** Kahn collects X. A and B are in the cycle; C is merely blocked by B.

**Exercise D — Parallelization.** In the graph `A → B`, `B → C`, `B → D`, `C → E`, `D → E`, when can C and D run in parallel?

**Hint:** After B completes and both C and D are ready. E only runs after both complete.

**Exercise E — Resources.** A graph has 20 ready tasks, but the executor has only 4 workers. What should the scheduler do?

**Hint:** Submit at most as many tasks as capacity permits, keep the remaining ready tasks in a bounded queue, and continue as workers finish. Topological order does not permit bypassing resource quotas.

## 16. Takeaways

**Topological order** ensures every predecessor comes before its dependents in a DAG. Kahn's algorithm finds an order using in-degrees and a ready queue; DFS finds an order using finish times and can detect cycles via back edges. Both can run in `O(V+E)` with an adjacency list.

Topological order is the foundation for scheduling, but it **does not imply an optimal execution schedule or mandatory sequential execution**. The scheduler can run ready tasks in parallel, provided it respects dependencies, resource limits, and failure policies. If a graph contains cycles, an explicit feedback/iteration model is needed or the graph must be fixed before applying topological scheduling.
