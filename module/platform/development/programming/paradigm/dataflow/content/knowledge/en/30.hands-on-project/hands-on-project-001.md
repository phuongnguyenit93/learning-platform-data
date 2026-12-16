# Modeling an Expression as a DAG and Executing by Dependencies

## 1. Project Goal

In this project, you build an arithmetic expression executor following the **dataflow graph** model. Each value or operation is a node; directed edges represent dependency relationships. The executor validates the graph, determines a valid order, and runs independent nodes in parallel using Java 17 and `CompletableFuture`.

The input is a DAG modeled in code. The output is the value of the target node along with status information for intermediate nodes. The project focuses on three capabilities:

1. Representing an expression as a Directed Acyclic Graph (DAG).
2. Checking dependencies, referenced nodes, and cycles before running.
3. Executing a node once all of its dependencies have completed, while exploiting parallelism across independent branches.

You will complete a console program runnable with JDK 17 without needing an external dataflow framework. This approach makes the graph, dependencies, and scheduling mechanism clear before moving to a distributed runtime.

```mermaid
flowchart TD
    A["a = 6"] --> SUM["sum = a + b"]
    B["b = 4"] --> SUM
    A --> MUL["product = a * c"]
    C["c = 3"] --> MUL
    SUM --> COMBINE["combine = sum * product"]
    MUL --> COMBINE
    COMBINE --> RESULT["result = combine - b"]
    B --> RESULT
```

The corresponding expression:

\[
result=(a+b)\times(a\times c)-b
\]

With `a=6`, `b=4`, `c=3`:

\[
result=(6+4)\times(6\times3)-4=176
\]

The two branches `sum` and `product` can run independently once their inputs are ready. The `combine` node must wait for both branches; the `result` node must wait for `combine` and `b`.

## 2. Context in the DATAFLOW_PROGRAMMING Module

The **DATAFLOW_PROGRAMMING** module helps you understand the dataflow programming paradigm, where tasks execute according to data flow and dependency relationships are represented by graphs. Module topics include pipeline design, stream composition, scheduling, backpressure, distributed processing, and implementations with CompletableFuture or Reactive Streams.

This lesson belongs to the **Hands-on Projects** chapter. It connects the concepts of graphs, dependencies, topological ordering, scheduling, and asynchronous execution into a runnable and testable program.

After completing the project, you can:

- Convert an expression into nodes and directed edges.
- Distinguish a DAG from an expression tree and a cyclic graph.
- Check for missing dependencies, duplicate node IDs, and cycles.
- Compute a topological order using Kahn's algorithm.
- Create one future per node and reuse that future when multiple nodes depend on the same result.
- Run ready nodes on an executor without blocking threads to wait for dependencies.
- Handle errors and determine the blast radius on downstream nodes.
- Measure per-node execution time and evaluate executor limits.

## 3. Scope and Output Requirements

### 3.1. Required Functionality

| Code | Requirement | Expected Result |
|---|---|---|
| FR-01 | Declare nodes with ID, dependencies, and operation | Graph accurately describes the expression |
| FR-02 | Detect duplicate node IDs | Invalid graph is rejected |
| FR-03 | Detect non-existent dependencies | Clearly reports the missing referenced node |
| FR-04 | Detect cycles | Cyclic graph is not executed |
| FR-05 | Produce a topological order | Every dependency precedes its consumers |
| FR-06 | Execute by dependency | Node runs only after inputs have completed |
| FR-07 | Exploit independent branches | Nodes without mutual dependencies can run concurrently |
| FR-08 | Share node results | A node is evaluated only once in a single graph run |
| FR-09 | Propagate errors | Downstream nodes depending on a failed node do not run their operation |
| FR-10 | Return target node result | For the sample expression, the result is 176 |

### 3.2. Intentional Limitations

The project uses `long` values and graphs declared in code. You do not yet need to write a string expression parser, perform common subexpression elimination, distribute tasks over a network, or persist graphs. These are extension directions once the basic evaluator works.

The operations in the example are pure functions: the same input yields the same output and produces no side effects. This makes retrying, testing, and parallel execution more predictable.

## 4. Environment and Project Structure

Requirements:

- JDK 17 or higher.
- A terminal with `javac` and `java` in PATH.
- A dedicated working directory for the project.

Minimal project:

```text
dag-expression/
└── DagExpressionDemo.java
```

The program places the `Node`, `Dag`, and `DagExecutor` types as nested types in a single file so it can be compiled directly. As the project grows, you can separate them into their own packages.

Compile and run:

```bash
javac --release 17 DagExpressionDemo.java
java DagExpressionDemo
```

Main output:

```text
Topological order: [a, b, c, sum, product, combine, result]
sum = 10
product = 18
combine = 180
result = 176
PASS: shared dependency evaluated once
PASS: topological order respects dependencies
PASS: unknown dependency rejected
PASS: cycle rejected
PASS: self cycle rejected
PASS: downstream failure propagated
PASS: independent branch completed
```

The node order may differ if the declaration order or queue structure changes, as long as every dependency is processed before its consumers. Do not use the printed order as proof that nodes ran sequentially; topological order is only a valid order for building the schedule.

## 5. Data Model Design

### 5.1. Node

Each node has three components:

| Field | Meaning |
|---|---|
| `id` | Unique identifier within the graph |
| `dependencies` | List of IDs of nodes providing inputs |
| `operation` | Function receiving the list of dependency values and returning a result |

Constant nodes have no dependencies. Compute nodes have one or more dependencies. For the sample expression:

| Node | Dependencies | Operation |
|---|---|---|
| a | — | Return 6 |
| b | — | Return 4 |
| c | — | Return 3 |
| sum | a, b | a + b |
| product | a, c | a × c |
| combine | sum, product | sum × product |
| result | combine, b | combine − b |

### 5.2. Directed edge

If node `x` depends on node `a`, create edge `a → x`. Edges follow the data direction from producer to consumer. Do not reverse edge direction when computing indegrees.

### 5.3. DAG

A Directed Acyclic Graph is a directed graph without cycles. A node can have multiple consumers. This is an important difference between a DAG and an expression tree: node `a` is reused by both `sum` and `product`, so the graph has a shared dependency.

### 5.4. Separating Graph from Executor

`Dag` is responsible for structure and validity. `DagExecutor` is responsible for execution. Separating the two allows testing the graph independently of the thread pool and swapping the scheduler without changing the data model.

## 6. Graph Validation Algorithm Design

Before creating any tasks, verify:

1. The node list is non-empty.
2. IDs are non-null/non-blank and unique.
3. Every dependency references an existing node.
4. A node does not declare duplicate copies of the same dependency.
5. The graph has no cycles.

You should not start executing and only discover a cycle midway. Otherwise some nodes might already have run or produced side effects before the graph is rejected.

### 6.1. Topological Sort with Kahn's Algorithm

Kahn's algorithm:

1. Compute each node's indegree as its number of incoming dependencies.
2. Put nodes with indegree 0 into a queue.
3. Remove a node from the queue and append it to the result.
4. For each consumer of that node, decrement its indegree by one.
5. When a consumer's indegree reaches 0, add it to the queue.
6. If the number of nodes in the result is less than the total number of nodes, the graph contains a cycle.

Complexity:

\[
O(V+E)
\]

Where V is the number of nodes and E is the number of dependency edges.

### 6.2. Why Does Kahn's Algorithm Detect Cycles?

Any node in a cycle always retains at least one dependency that has not been removed from the cycle. Therefore its indegree can never reach 0 during processing. After the queue empties, if any nodes have not been added to the result, the graph contains a cycle.

### 6.3. Checking Missing Dependencies

Kahn's algorithm assumes a valid node set. Before running Kahn, iterate over every dependency and verify that the ID exists. This produces a clearer error message than letting a null error occur when the executor looks up the map.

## 7. Complete Implementation in Java 17

Create `DagExpressionDemo.java` with the following contents:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public class DagExpressionDemo {

    record Node(
            String id,
            List<String> dependencies,
            Function<List<Long>, Long> operation) {

        Node {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                        "Node id must not be blank");
            }
            dependencies = List.copyOf(dependencies);
            if (new HashSet<>(dependencies).size()
                    != dependencies.size()) {
                throw new IllegalArgumentException(
                        "Duplicate dependency in node: " + id);
            }
            Objects.requireNonNull(operation, "operation");
        }

        static Node constant(String id, long value) {
            return new Node(id, List.of(), ignored -> value);
        }

        static Node compute(
                String id,
                List<String> dependencies,
                Function<List<Long>, Long> operation) {
            return new Node(id, dependencies, operation);
        }
    }

    static final class Dag {
        private final Map<String, Node> nodes;

        Dag(List<Node> definitions) {
            Objects.requireNonNull(definitions, "definitions");
            if (definitions.isEmpty()) {
                throw new IllegalArgumentException(
                        "DAG must contain at least one node");
            }

            Map<String, Node> copy = new LinkedHashMap<>();
            for (Node node : definitions) {
                Objects.requireNonNull(node, "node");
                if (copy.putIfAbsent(node.id(), node) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate node id: " + node.id());
                }
            }

            for (Node node : copy.values()) {
                for (String dependency : node.dependencies()) {
                    if (!copy.containsKey(dependency)) {
                        throw new IllegalArgumentException(
                                "Node " + node.id()
                                + " references missing dependency "
                                + dependency);
                    }
                }
            }

            this.nodes = Collections.unmodifiableMap(copy);
            topologicalOrder(); // Reject cycles before execution.
        }

        List<Node> topologicalOrder() {
            Map<String, Integer> indegree = new LinkedHashMap<>();
            Map<String, List<String>> consumers = new LinkedHashMap<>();

            for (Node node : nodes.values()) {
                indegree.put(node.id(), node.dependencies().size());
                consumers.put(node.id(), new ArrayList<>());
            }

            for (Node node : nodes.values()) {
                for (String dependency : node.dependencies()) {
                    consumers.get(dependency).add(node.id());
                }
            }

            Queue<String> ready = new ArrayDeque<>();
            indegree.forEach((id, degree) -> {
                if (degree == 0) {
                    ready.add(id);
                }
            });

            List<Node> ordered = new ArrayList<>();
            while (!ready.isEmpty()) {
                String id = ready.remove();
                ordered.add(nodes.get(id));

                for (String consumer : consumers.get(id)) {
                    int remaining = indegree.compute(
                            consumer,
                            (ignored, degree) -> degree - 1);
                    if (remaining == 0) {
                        ready.add(consumer);
                    }
                }
            }

            if (ordered.size() != nodes.size()) {
                throw new IllegalArgumentException(
                        "DAG contains a cycle");
            }
            return List.copyOf(ordered);
        }

        Map<String, Node> nodes() {
            return nodes;
        }
    }

    static final class DagExecutor {
        private final Executor executor;

        DagExecutor(Executor executor) {
            this.executor = Objects.requireNonNull(
                    executor, "executor");
        }

        Map<String, CompletableFuture<Long>> execute(Dag dag) {
            Map<String, CompletableFuture<Long>> futures =
                    new LinkedHashMap<>();

            for (Node node : dag.topologicalOrder()) {
                List<CompletableFuture<Long>> inputs =
                        node.dependencies().stream()
                                .map(futures::get)
                                .toList();

                CompletableFuture<Void> ready =
                        CompletableFuture.allOf(
                                inputs.toArray(
                                        CompletableFuture<?>[]::new));

                CompletableFuture<Long> value =
                        ready.thenApplyAsync(ignored -> {
                            List<Long> arguments = inputs.stream()
                                    .map(CompletableFuture::join)
                                    .toList();
                            Long result =
                                    node.operation().apply(arguments);
                            return Objects.requireNonNull(
                                    result,
                                    "Node returned null: " + node.id());
                        }, executor);

                futures.put(node.id(), value);
            }

            return Collections.unmodifiableMap(futures);
        }
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            AtomicInteger aExecutions = new AtomicInteger();

            Dag expression = new Dag(List.of(
                    Node.compute("a", List.of(), ignored -> {
                        aExecutions.incrementAndGet();
                        return 6L;
                    }),
                    Node.constant("b", 4L),
                    Node.constant("c", 3L),
                    Node.compute("sum", List.of("a", "b"),
                            values -> Math.addExact(
                                    values.get(0), values.get(1))),
                    Node.compute("product", List.of("a", "c"),
                            values -> Math.multiplyExact(
                                    values.get(0), values.get(1))),
                    Node.compute("combine", List.of("sum", "product"),
                            values -> Math.multiplyExact(
                                    values.get(0), values.get(1))),
                    Node.compute("result", List.of("combine", "b"),
                            values -> Math.subtractExact(
                                    values.get(0), values.get(1)))
            ));

            System.out.println("Topological order: "
                    + expression.topologicalOrder().stream()
                            .map(Node::id)
                            .toList());
            verifyTopologicalOrder(expression);

            Map<String, CompletableFuture<Long>> results =
                    new DagExecutor(pool).execute(expression);
            CompletableFuture.allOf(
                    results.values().toArray(
                            CompletableFuture<?>[]::new)).join();

            assertValue(results, "sum", 10L);
            assertValue(results, "product", 18L);
            assertValue(results, "combine", 180L);
            assertValue(results, "result", 176L);

            if (aExecutions.get() != 1) {
                throw new AssertionError(
                        "Shared node a must execute exactly once");
            }
            System.out.println(
                    "PASS: shared dependency evaluated once");

            verifyInvalidGraphs();
            verifyFailurePropagation(pool);
        } finally {
            shutdown(pool);
        }
    }

    private static void assertValue(
            Map<String, CompletableFuture<Long>> results,
            String id,
            long expected) {
        long actual = results.get(id).join();
        if (actual != expected) {
            throw new AssertionError(
                    id + ": expected " + expected + ", got " + actual);
        }
        System.out.println(id + " = " + actual);
    }

    private static void verifyInvalidGraphs() {
        expectInvalid("unknown dependency", () ->
                new Dag(List.of(
                        Node.compute("x", List.of("missing"),
                                ignored -> 1L))));

        expectInvalid("cycle", () ->
                new Dag(List.of(
                        Node.compute("x", List.of("y"),
                                values -> values.get(0)),
                        Node.compute("y", List.of("x"),
                                values -> values.get(0)))));

        expectInvalid("self cycle", () ->
                new Dag(List.of(
                        Node.compute("x", List.of("x"),
                                values -> values.get(0)))));

        expectInvalid("duplicate node id", () ->
                new Dag(List.of(
                        Node.constant("x", 1L),
                        Node.constant("x", 2L))));
    }

    private static void verifyTopologicalOrder(Dag dag) {
        List<Node> order = dag.topologicalOrder();
        Map<String, Integer> positions = new LinkedHashMap<>();
        for (int i = 0; i < order.size(); i++) {
            positions.put(order.get(i).id(), i);
        }
        for (Node node : order) {
            for (String dependency : node.dependencies()) {
                if (positions.get(dependency) >= positions.get(node.id())) {
                    throw new AssertionError(
                            "Dependency must precede consumer: "
                            + dependency + " -> " + node.id());
                }
            }
        }
        System.out.println("PASS: topological order respects dependencies");
    }

    private static void expectInvalid(
            String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(
                    "Expected invalid graph: " + label);
        } catch (IllegalArgumentException expected) {
            System.out.println("PASS: " + label + " rejected");
        }
    }

    private static void verifyFailurePropagation(Executor executor) {
        Dag graph = new Dag(List.of(
                Node.constant("input", 1L),
                Node.compute("broken", List.of("input"), values -> {
                    throw new IllegalStateException("simulated failure");
                }),
                Node.compute("dependent", List.of("broken"),
                        values -> values.get(0) + 1L),
                Node.constant("independent", 7L)
        ));

        Map<String, CompletableFuture<Long>> results =
                new DagExecutor(executor).execute(graph);

        try {
            results.get("dependent").join();
            throw new AssertionError(
                    "Dependent node should fail");
        } catch (CompletionException expected) {
            System.out.println(
                    "PASS: downstream failure propagated");
        }

        long independent = results.get("independent").join();
        if (independent != 7L) {
            throw new AssertionError(
                    "Independent branch should still complete");
        }
        System.out.println(
                "PASS: independent branch completed");
    }

    private static void shutdown(ExecutorService pool) {
        pool.shutdown();
        try {
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

## 8. Reading the Execution Flow

### 8.1. Building the Graph Before Running

The `Dag` constructor builds an ID map, checks for duplicate IDs and missing dependencies, and then calls `topologicalOrder()` to reject cycles. In this way, invalid graphs are rejected before the executor creates any tasks.

### 8.2. Creating Futures in Topological Order

`DagExecutor` iterates through nodes in topological order. When processing a node, the futures for all of its dependencies already exist in the map. It gathers the input futures and creates:

```java
CompletableFuture<Void> ready =
        CompletableFuture.allOf(inputFutures);
```

`allOf` completes when all dependencies complete. Then `thenApplyAsync` submits the operation to the executor. Nodes that become ready together can be processed concurrently by different workers.

### 8.3. Why Can `join` Be Used Inside the Operation?

The operation only runs after `allOf` completes successfully. Therefore the input futures have already completed when the lambda calls `join()`; this retrieves an already available result rather than waiting on a running dependency. Avoid calling `join()` before `allOf` because doing so can block workers and cause starvation/deadlock on small executors.

### 8.4. Shared Dependencies Have a Single Future

The `futures` map stores exactly one future per node ID. If two consumers both depend on `a`, both retrieve the same future. The operation for `a` is not re-created per consumer.

This is what allows a DAG to share computation more efficiently than duplicating branches into two independent trees.

### 8.5. Parallelism Is Bounded by Graph and Executor

The executor has four workers in the example, but the graph does not necessarily have four nodes running concurrently at all times. Only nodes whose dependencies are all satisfied are ready; the critical path and the number of independent branches limit the level of parallelism.

## 9. Project Implementation Milestones

Follow this order so each layer can be tested:

| Milestone | Task | Completion Criteria |
|---|---|---|
| M1 | Create Node and declare expression | Each node has ID, dependencies, and operation |
| M2 | Create Dag and validate | Rejects duplicate IDs, missing dependencies, and cycles |
| M3 | Implement Kahn topological sort | Every edge goes from an earlier node to a later consumer |
| M4 | Implement DagExecutor | One future/node, dependencies awaited via allOf |
| M5 | Run sample expression | Target node yields 176 |
| M6 | Test shared dependency | Node a executes exactly once |
| M7 | Test failures | Downstream node fails; independent branch still completes |
| M8 | Add metrics and reporting | Records duration, status, and failed node |

Do not move on to concurrency tuning before testing correctness and failure semantics.

## 10. Correctness Testing

### 10.1. Testing Topological Order

For each node, the position of every dependency in the order must be smaller than the position of that node. A unique order among independent nodes is not required.

### 10.2. Testing Invalid Graphs

| Case | Input | Result |
|---|---|---|
| Missing dependency | x depends on missing | Rejected before execution |
| Duplicate ID | Two nodes with same ID x | Rejected |
| Direct cycle | x → y → x | Rejected |
| Self-cycle | x depends on itself x | Rejected |
| Empty graph | No nodes | Rejected |
| Duplicate dependency | x declares [a, a] | Rejected |

### 10.3. Testing Values

Verify intermediate nodes, not just the target node. If you only check 176, errors in two nodes could accidentally cancel each other out.

Expected:

| Node | Value |
|---|---:|
| a | 6 |
| b | 4 |
| c | 3 |
| sum | 10 |
| product | 18 |
| combine | 180 |
| result | 176 |

### 10.4. Testing Shared Dependencies

Use an `AtomicInteger` incremented inside node `a`'s operation. After all futures succeed, verify the counter equals 1. This checks that the executor shares futures by node ID.

### 10.5. Testing Failure Propagation

Make node `broken` throw an exception. Node `dependent` must complete exceptionally and its operation must not run. Node `independent`, which does not depend on `broken`, can still complete successfully.

Note: `CompletableFuture.allOf` across the entire graph will complete exceptionally if at least one future fails. When per-branch results are needed, observe individual futures or build a status aggregator that preserves the root error.

## 11. Failure Semantics and Example Limitations

### 11.1. Dependency Failure

If a dependency fails, the consumer's `allOf` completes exceptionally; the consumer's compute lambda does not run. The error continues propagating to downstream nodes that depend on that consumer.

### 11.2. Independent Branches

An error in one branch does not automatically cancel branches that have no dependency on it. This behavior is useful when a graph has multiple independent outputs.

### 11.3. Cancellation

Canceling a consumer future does not by default cancel shared dependency futures. In real graphs, cancellation requires an explicit policy: cancel the entire graph, cancel descendants, or merely stop caring about one output. Do not blindly propagate cancellation to a shared node if other consumers remain.

### 11.4. Retry

Only retry operations whose semantics allow it. Pure computations can be re-run more easily than side effects. If a node writes to a database or calls an API, you need an idempotency key, deduplication, or a transaction boundary before retrying.

### 11.5. Arithmetic Overflow

The `long` type is bounded. The example uses `Math.addExact`, `Math.multiplyExact`, and `Math.subtractExact` to throw `ArithmeticException` on overflow instead of silently wrapping around. For decimal numbers or financial precision, choose appropriate data types and rounding rules.

## 12. Observability and Performance Measurement

To understand the executor, record per-node metrics:

| Metric | Meaning |
|---|---|
| Node ready count | Number of nodes with all dependencies satisfied |
| Queue wait | Time from when the last dependency completes until a worker starts |
| Execution duration | Time spent running the operation |
| Completion status | Success, failed, or cancelled |
| Active worker | Number of workers currently executing |
| Executor queue depth | Number of tasks waiting for a worker |
| Critical path duration | Total time along the longest dependency path |
| Graph completion time | Time from start until target output completes |

### 12.1. Separating Queue Wait and Execution Time

If a node takes 500 ms from when its dependencies are ready until completion, you cannot conclude the operation took 500 ms. It may have waited 450 ms in the executor queue and spent only 50 ms processing. Measure these two intervals separately to know whether to optimize the scheduler or the computation.

### 12.2. Critical Path

For a DAG with measured node durations, the critical path is the dependency path with the greatest total duration. Adding workers only helps when independent nodes are available to run in parallel; it cannot shorten a strictly sequential chain of dependencies.

### 12.3. Metric Cardinality

Use graph ID, node type, or operation name with a bounded set of values. Do not use event IDs or raw keys as metric labels. Specific IDs belong in sampled traces or logs.

### 12.4. Instrumentation Must Not Slow Down the Graph

The metric adapter should be non-blocking, best-effort, and must not throw exceptions into the operation. Writing synchronous logs or exporting metrics over the network on worker threads can turn telemetry into a new bottleneck.

### 12.5. Measuring Queue Wait and Execution Duration

Record a timestamp when the last dependency completes, then measure when the executor begins running the operation. The example below shows additional instrumentation inside `DagExecutor`; it requires importing `AtomicLong` and providing a non-blocking `NodeMetrics` adapter:

```java
interface NodeMetrics {
    void recordQueueWait(String nodeId, long nanos);
    void recordExecution(String nodeId, long nanos);
    void recordFailure(String nodeId, Throwable error);
}
```

In `DagExecutor`, add the field `private final NodeMetrics metrics` and pass this adapter via the constructor.

```java
AtomicLong readyAt = new AtomicLong();
ready.whenComplete((ignored, error) -> {
    if (error == null) {
        readyAt.set(System.nanoTime());
    }
});

CompletableFuture<Long> value = ready.thenApplyAsync(ignored -> {
    long started = System.nanoTime();
    metrics.recordQueueWait(
            node.id(), started - readyAt.get());
    try {
        List<Long> arguments = inputs.stream()
                .map(CompletableFuture::join)
                .toList();
        return Objects.requireNonNull(
                node.operation().apply(arguments));
    } finally {
        metrics.recordExecution(
                node.id(), System.nanoTime() - started);
    }
}, executor);

value.whenComplete((result, error) -> {
    if (error != null) {
        metrics.recordFailure(node.id(), error);
    }
});
```

`readyAt` is recorded when all dependencies complete; the difference up to `started` is the approximate executor wait time. The interval from `started` to `recordExecution` covers the operation plus reading already-completed inputs. If you need pure computation timing, place the timer tightly around the `operation.apply` call. The metrics adapter must be non-blocking and must not throw exceptions; otherwise, measurement alters the very latency being observed.

## 13. Executor Limits and Backpressure

The example uses `Executors.newFixedThreadPool(4)` for readability. This thread pool uses an unbounded queue; do not copy that configuration as-is into a system handling large graphs or uncontrolled workloads.

In production environments:

- bound the number of workers according to CPU/I/O profile;
- use a bounded queue or admission control;
- define behavior when the queue is full: reject, caller-runs, pause producer, or persist backlog;
- limit the number of in-flight graphs and nodes;
- do not block workers waiting on other futures;
- separate pools for blocking I/O and CPU-bound computation;
- monitor queue age, rejections, and completion rate.

If a graph is very large, creating all futures up front can increase memory usage. You can use a scheduler that dispatches nodes as dependencies complete, while still ensuring each node is scheduled only once and graph state remains bounded.

## 14. Complexity and Scalability Analysis

### 14.1. Graph Validation

Kahn's topological sort takes `O(V+E)` time and `O(V+E)` memory for indegrees, adjacency lists, and the queue.

### 14.2. Future per Node

The executor holds one future per node, so minimum memory grows as `O(V)`, excluding dependency lists, result values, and the task queue.

### 14.3. Scheduling Overhead

Very small nodes may spend less time computing than the overhead of creating a future, submitting a task, and coordinating dependencies. In such cases, fusing small nodes into a single operation or batching can be more efficient, provided useful parallelism is preserved.

### 14.4. Parallel Speedup

If two independent branches can run in parallel, graph completion time can approach the duration of the slower branch plus post-join steps, rather than the sum of both branches. However, speedup is bounded by the critical path, worker count, contention, and scheduling overhead.

## 15. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Reversing dependency edge direction | Nodes execute in wrong order | Standardize edge producer → consumer |
| Skipping cycle validation | Graph may fail to make progress | Run Kahn before execution |
| Creating a new future per consumer | Shared node evaluated multiple times | Map one future per node ID |
| Calling join before allOf | Blocks worker, risk of starvation | Compose on dependency futures |
| Using common pool for blocking I/O | Starves other tasks | Dedicated executor, bounded concurrency |
| Unbounded queue | Unbounded memory growth under overload | Bounded queue/admission control |
| Retrying non-idempotent side effects | Duplicate writes or repeated side effects | Idempotency/transactions |
| Checking only the target node | Intermediate bugs may cancel out | Assert each node |
| Treating topological order as actual run order | Misunderstands parallelism | Distinguish schedule order from completion time |
| Writing metrics synchronously | Observability becomes a bottleneck | Non-blocking instrumentation |

## 16. Extending the Project

Once the baseline satisfies the acceptance criteria, you can extend it in order:

1. **Typed DAG:** replace `Long` with generic types so nodes accept/return multiple data types.
2. **Expression parser:** parse expression strings and build the graph automatically.
3. **Common subexpression elimination:** identify identical subexpressions to share nodes.
4. **Graph visualization:** export DOT/Mermaid from actual nodes and edges.
5. **Bounded scheduler:** schedule nodes only when capacity is available, supporting admission control.
6. **Cancellation policy:** define cancellation of outputs, descendants, or the whole graph.
7. **Retry policy:** retry by error type, deadline, and idempotency.
8. **Distributed execution:** serialize node descriptors and dispatch tasks to workers; requires managing network, versions, and remote results.
9. **Reactive Streams:** turn node outputs into streams and design demand/backpressure at edges.
10. **Persistent execution:** persist node status/results to resume after process failure.

Do not put all extensions into the first version. Every change needs corresponding semantics, tests, and metrics.

## 17. Acceptance Criteria

The project meets requirements when:

- [ ] The sample expression is represented as a DAG with a shared dependency.
- [ ] The graph rejects duplicate node IDs and non-existent dependencies.
- [ ] The graph rejects cycles before execution.
- [ ] The topological order satisfies every dependency edge.
- [ ] A node runs only after all its dependencies succeed.
- [ ] Independent branches can run concurrently on the executor.
- [ ] Each node has exactly one future per graph execution.
- [ ] Intermediate values are correct: 10, 18, 180.
- [ ] Target node value equals 176.
- [ ] An error at a node propagates to descendants and does not automatically cancel independent branches.
- [ ] The executor is shut down properly.
- [ ] Logs/metrics distinguish queue wait from execution duration.

## 18. Self-Check Exercises

**Exercise 1 — Draw the graph.** Represent `x=(a+b)×(c-d)` as a DAG. List nodes, dependencies, and nodes that can run in parallel.

**Exercise 2 — Topological order.** Given edges `a→c`, `b→c`, `c→d`, and `b→e`, provide a valid topological order.

**Exercise 3 — Cycle.** If edge `d→a` is added to the graph in Exercise 2, what happens? Why can Kahn's algorithm not place all nodes into the output?

**Exercise 4 — Shared dependency.** If node `a` is used by 10 consumers, why keep a single future for `a` instead of recreating the computation 10 times?

**Exercise 5 — Failure.** Node `left` fails; `join` depends on `left` and `right`; node `audit` depends only on `right`. Predict which futures succeed and which complete exceptionally.

**Exercise 6 — Executor.** A graph has 100 independent nodes, but the executor has 4 workers. Assuming no other limits, at most how many nodes can execute concurrently?

**Exercise 7 — Critical path.** Branch A has sequential nodes of 20 ms and 30 ms; branch B has an 80 ms node; then `join` needs both and runs for 10 ms. Estimate the ideal minimum time if A and B run in parallel.

**Exercise 8 — Backpressure.** A graph has 1 million nodes and the executor uses an unbounded queue. State two memory risks and how to control them.

**Exercise 9 — Side effect.** A node sends a payment to an API and times out. Why can retrying cause duplicate payment records? What needs to be added?

**Exercise 10 — Extension.** Propose a way to add per-node queue wait and execution duration metrics without blocking workers.

### Suggested Answers

- **Exercise 1:** Input nodes a, b, c, d; node sum depends on a, b; node diff depends on c, d; node result depends on sum, diff. Both sum and diff are independent once inputs are ready.
- **Exercise 2:** For example a, b, c, e, d or b, a, e, c, d. The constraints are a, b before c; c before d; b before e.
- **Exercise 3:** There is a cycle a→c→d→a. Some nodes in the cycle keep an indegree greater than 0, so the queue empties before all nodes are output.
- **Exercise 4:** One future per node ensures the computation is shared and avoids recomputation, reducing CPU usage and keeping results consistent within a graph run.
- **Exercise 5:** `left` is exceptional; `join` is exceptional because its dependency `left` failed; `audit` can succeed if `right` succeeds.
- **Exercise 6:** At most 4 nodes execute concurrently; the remaining nodes wait in the executor, assuming no other tasks use the pool.
- **Exercise 7:** Branch A takes 50 ms, branch B takes 80 ms; `join` waits for the slower branch and then runs 10 ms. Ideal time is around 90 ms, ignoring scheduling/communication overhead.
- **Exercise 8:** Futures/results and queued tasks hold object graphs; the queue can grow until heap exhaustion. Use a bounded queue, admission control, limits on in-flight graphs/nodes, and incremental scheduling by dependencies.
- **Exercise 9:** The server may have already processed the payment while the response was lost. Use an idempotency key, query transaction status, or use a transaction protocol before retrying.
- **Exercise 10:** Record timestamps when a node becomes ready and when a worker starts; record execution duration with a timer around the operation. Emit metrics through a non-blocking adapter, avoiding synchronous network/log calls inside workers.

## 19. Summary

This project turned an arithmetic expression into a DAG of nodes and dependency edges, validated the graph with Kahn's topological sort, and executed it with one future per node. `CompletableFuture.allOf` ensures a consumer runs only after all dependencies complete; `thenApplyAsync` submits operations to an executor so independent branches can run in parallel.

In **DATAFLOW_PROGRAMMING**, this is the foundation for scaling up to larger pipelines: pre-execution graph validation, computation sharing, dependency-driven scheduling, failure propagation, and backpressure. When extending, bound queues/in-flight work, measure queue wait separately from execution time, define cancellation/retry semantics, and verify correctness after every change.
