# Dead Node Elimination and Common Subexpression Elimination

A dataflow graph can contain nodes that no longer contribute to observable results. This happens when a pipeline branch is retired, an output is no longer used by consumers, or a refactoring leaves behind intermediate computations with no downstream need. The graph can also contain multiple nodes performing the same computation on the same input version, causing CPU, I/O, and memory to be spent repeatedly.

Two important optimization techniques address these two problems:

- **Dead node elimination / dead code elimination:** removing nodes that cannot affect required outputs or side effects.
- **Common subexpression elimination (CSE):** identifying equivalent computations and sharing one common result instead of executing them multiple times.

Both are graph transformations. They can reduce node count, execution count, intermediate data volume, and scheduler pressure. However, they may only be applied when semantics are preserved. A node not connected to a data output may still write audit logs, emit metrics, update state, or send notifications; computations with the same name are not necessarily equivalent if configuration, input versions, or side effects differ.

This lesson belongs to the **Graph Optimization** chapter of the DATAFLOW_PROGRAMMING module. The focus is on finding live nodes from observable outputs, preserving nodes with side effects, merging equivalent pure expressions, evaluating the cost of sharing results, and testing to ensure the optimized graph still behaves correctly.

## 1. Why Does a Graph Need Simplification?

Consider an order processing pipeline:

~~~mermaid
flowchart LR
    I["Order events"] --> N["Normalize"]
    N --> V["Validate"]
    V --> T["Calculate total"]
    T --> O["Order output"]
    N --> D["Debug formatting"]
    D --> X["Old debug sink"]
    T --> R["Revenue report"]
    T --> A["Audit write"]
~~~

If the old debug sink has been removed from production, the Debug formatting branch no longer contributes to required outputs. The runtime may still continue parsing, formatting, and allocating objects for this branch if the graph is not optimized.

If both Revenue report and Order output need the same Calculate total computation with the same inputs and configuration, creating two independent nodes can cause the calculation to run twice.

Common impacts:
- CPU spent on branches with no remaining consumers.
- Repeated I/O and network requests.
- Extra intermediate objects increasing garbage collection.
- Scheduler managing more nodes and edges than necessary.
- Checkpoints or materializations holding state that no longer has value.
- Increased latency due to queues, backpressure, and contention.
- Unpredictable operational costs when graphs are generated dynamically.

Graph optimization aims to eliminate unnecessary work and share reusable work while preserving outputs and committed effects.

## 2. Graph Model and Traversal Direction

In this lesson, edges are directed from upstream to downstream:

~~~text
input -> transform -> consumer
~~~

A downstream node depends on the upstream nodes connected to it. An output sink is where results leave the graph to reach users, databases, message brokers, files, or another system.

To eliminate unused nodes, we start from observable points and traverse backward along dependencies:
- A required output is a root.
- A node with a side effect that must execute is also a root.
- Every upstream dependency of the roots must be retained.
- Unvisited nodes are candidates for elimination.

~~~mermaid
flowchart BT
    O["Observable output"] --> C["Transform C"]
    C --> A["Input A"]
    C --> B["Input B"]
    X["Unused transform"] --> Y["Unused result"]
    S["Required side effect"] --> D["Audit input"]
~~~

Computation flows from upstream to downstream, whereas liveness discovery flows backward from roots to dependencies. For a DAG, DFS or BFS traversal can be used. Maintain a `visited` set to avoid revisiting nodes with multiple dependency paths.

## 3. Live Nodes and Dead Nodes

A node is considered **live** if it can affect at least one output or side effect covered by the execution contract.

A node is **dead** when there is no dependency path from that node to any observable root and it produces no side effect that must be kept.

| Case | Keep node? | Reason |
|---|---|---|
| On a path to a required output | Yes | Its values affect the result |
| Is a required output sink | Yes | It is an observable result |
| Writes mandatory audit logs | Yes | Side effect is part of the contract |
| Emits metrics required for operations | Per contract | May be an observable effect |
| Only produces values with no consumer | No | Result is unused |
| Disabled debug branch with no preserved side effects | No | Does not affect required behavior |
| Stateful node with active timers/triggers | Usually keep | May emit outputs or alter state later |

Do not define liveness solely by whether a node has downstream edges. An output sink typically has no downstream edges yet must still be kept. Conversely, a node with downstream edges whose entire branch connects to no output can still be dead.

## 4. Observable Roots: Where to Start?

The root set determines the outcome of dead node elimination. If this set is incomplete, the optimizer may delete work that users or systems still need.

Roots typically include:
- Configured and enabled sinks.
- Outputs requested by an API or query plan.
- Committed side effects: database writes, event emissions, notification sends.
- State transitions that must occur even if no immediate output is emitted.
- Timers, triggers, or callbacks that can produce future effects.
- Diagnostics/metrics if they are part of the operational contract.

A graph may have multiple execution modes. For example, production mode does not need debug output, while audit mode must retain the audit branch. The root set must be computed for the specific run's configuration and permissions.

If outputs can be requested dynamically, the optimizer must preserve enough of the graph to serve valid outputs or build specialized plans per request. Never permanently prune a branch solely because the current run has not read it yet if the runtime allows consumers to subscribe later.

## 5. Dead Node Elimination: Reverse Reachability Algorithm

Conceptual algorithm:

~~~text
live = empty set
worklist = observable roots

while worklist is not empty:
    node = remove one item from worklist

    if node is already in live:
        continue

    add node to live

    for each dependency of node:
        add dependency to worklist

optimizedGraph = originalGraph restricted to live nodes
~~~

If the graph has V nodes and E edges, traversal has O(V + E) complexity when traversing the full graph. When only a small portion of the graph is retained, actual work is proportional to the backward-reachable region from the roots.

The algorithm needs an adjacency list or fast access to each node's dependencies. After finding the live set, construct a new graph containing only the retained nodes and the edges between them.

### Example

~~~mermaid
flowchart LR
    A["price"] --> C["subtotal"]
    B["quantity"] --> C
    C --> D["total"]
    D --> O["output"]
    A --> X["debug format"]
    X --> Y["unused sink"]
~~~

Starting from `output`:
- Keep `output`.
- Keep `total` because `output` needs `total`.
- Keep `subtotal` because `total` needs `subtotal`.
- Keep `price` and `quantity` because `subtotal` needs both inputs.
- There is no path from `debug format` to a required output, so remove `debug format` and `unused sink` if that sink is no longer enabled.

## 6. Preserving Side Effects and Impure Nodes

Dead code elimination is safest for pure computation: the same input and configuration always yield the same output without altering external state.

The following nodes commonly have side effects or are observable:
- Writing to a database or object storage.
- Publishing messages.
- Sending emails or making HTTP calls.
- Updating external counters/state.
- Writing audit logs.
- Registering timers or subscriptions.
- Emitting metrics/tracing if those metrics are part of operational requirements.

A node not wired to a data output may still need to run for its side effects. Therefore, an optimizer should distinguish:
- **Data dependency:** relationship needed to compute values.
- **Effect dependency:** relationship needed to preserve ordering or effects.
- **Control dependency:** condition deciding whether a node executes.

Side-effect nodes can be treated as independent roots, retaining all of their upstream dependencies. If an effect must occur after another node, the graph must also retain the corresponding ordering edge.

Do not delete a node merely because its return value is unread. For example, calling a payment function returns a confirmation code that the consumer ignores; the payment operation itself is still a side effect.

## 7. Stateful Operators and Timers Complicate Liveness

Stateful nodes can produce future outputs even without an obvious immediate downstream data edge. Examples:
- Window operators holding aggregates and emitting when a watermark arrives.
- Session operators holding inactivity timers.
- Dedup operators holding keys to block retries.
- Join operators holding records waiting for the other side.
- Feedback operators holding state for the next loop iteration.

When pruning, consider both future output emission and state lifecycle. If a timer can invoke a callback to a sink, that node is live. If state only exists for a removed output branch with no side effects, the state can be removed with the branch after ensuring no pending callbacks remain.

For a running graph, pruning needs a safe boundary:
1. Stop accepting new work for the graph region being modified.
2. Handle or cancel timers/subscriptions according to policy.
3. Wait for in-flight tasks to complete or cancel safely.
4. Update the graph and state ownership.
5. Release state/caches of removed nodes.

Simply deleting a node from an adjacency map while callbacks can still run causes use-after-dispose errors or side effects after the branch was removed.

## 8. What Is Common Subexpression Elimination?

CSE finds nodes performing the same computation over the same dependencies and configuration, then replaces multiple nodes with a single shared node.

Example:

~~~text
subtotalA = price * quantity
subtotalB = price * quantity
tax       = subtotalA * taxRate
total     = subtotalA + tax
summary   = formatCurrency(subtotalB)
~~~

Nodes `subtotalA` and `subtotalB` are equivalent if:
- Same `multiply` operation.
- Same `price` and `quantity` inputs.
- Same data types, precision, and configuration.
- Same input snapshots/versions.
- Pure computation whose result can be shared.

After CSE:

~~~text
subtotal = price * quantity
tax      = subtotal * taxRate
total    = subtotal + tax
summary  = formatCurrency(subtotal)
~~~

The graph eliminates one compute node and one execution. Consumers read a single canonical result.

~~~mermaid
flowchart TD
    P["price"] --> M["multiply"]
    Q["quantity"] --> M
    M --> T["tax"]
    M --> O["total"]
    M --> S["summary"]
~~~

CSE is not just result caching. It is a topology transformation: two nodes merge into one shared node. A cache can store multiple results keyed by version/key; CSE establishes directly in the graph that consumers are requesting the exact same expression.

## 9. Conditions for Two Computations to Be Considered Equivalent

Do not compare solely by operator name. A sufficiently safe signature typically includes:

| Component | Why it is needed |
|---|---|
| Operator/function identity | Distinguishes the operation |
| Canonical input identities | Same data sources and input order |
| Parameters/configuration | Precision, locale, filter, timeout, mode |
| Input/source versions | Prevents sharing results from different snapshots |
| Data type/schema | Avoids merging computations with different types or schemas |
| Execution semantics | Null handling, overflow, rounding, timezone |
| UDF/model version | Custom logic may change across deployments |
| Security/tenant context | Prevents sharing results across access boundaries |
| Side-effect/purity metadata | Only merges computations allowed to be shared |

For example, 64-bit integer multiplication and decimal multiplication with different rounding cannot be merged just because both are named `multiply`. Two identical SQL queries running against two different transaction snapshots are also not necessarily equivalent.

A signature missing configuration or source version can cause the optimizer to merge incorrectly and return one context's data to another context.

## 10. Pure, Deterministic, and Idempotent Are Not Synonymous

These three properties must be distinguished:

- **Pure:** result depends only on inputs, producing no observable side effects.
- **Deterministic:** same input and same context produce the same output.
- **Idempotent:** repeated execution does not change the final effect after the first execution.

CSE typically requires a pure and deterministic computation within the chosen execution context. Idempotency alone is not enough.

Examples:
- Calling an HTTP GET API may not change remote state yet return different results over time; it is not deterministic unless responses are versioned.
- Writing a fixed value twice may be idempotent, yet it is still a side effect and write counts may be observed via auditing.
- A clock-reading function returns a different time on each call; two calls cannot be merged into one result.
- A random function produces two different values; it cannot be replaced by one call if two consumers need two independent samples.

To optimize computations such as price lookups or time reads, make the snapshot/token/timestamp an explicit input so the computation becomes deterministic for that version.

## 11. Input Ordering and Commutative Operations

For non-commutative operations, dependency order is part of the signature:

~~~text
subtract(A, B) != subtract(B, A)
concat(A, B) != concat(B, A)
~~~

For commutative operations such as integer addition within a non-overflowing range, input order can be canonicalized to recognize:

~~~text
add(A, B) == add(B, A)
~~~

However, do not automatically sort inputs for every operator. Floating-point addition is not strictly associative due to rounding; decimal arithmetic has precision/scale; UDFs may observe argument order. CSE must rely on declared operator semantics, not guesses from function names.

An optimizer can carry metadata such as **commutative=true** or an operator-provided canonicalization function. Without such metadata, preserving input order in the signature is the safer choice.

## 12. Hash-Consing and Building Canonical Nodes

One way to implement CSE is **hash-consing**:
1. Traverse the graph in topological order.
2. Canonicalize already-merged dependencies.
3. Build a signature from the operator, config, and canonical inputs.
4. Look up the signature in an intern table.
5. If a node with the same signature already exists, map the current node to the canonical node.
6. Otherwise, store the current node as canonical.
7. Rewrite downstream edges to point to the canonical node.

~~~mermaid
flowchart TD
    N["Visit node"] --> I["Rewrite inputs to canonical nodes"]
    I --> H["Build expression signature"]
    H --> Q{"Signature exists?"}
    Q -->|Yes| M["Map to existing canonical node"]
    Q -->|No| C["Register this node"]
    M --> D["Continue to downstream"]
    C --> D
~~~

For a DAG, topological order ensures dependencies have already been canonicalized before processing downstream nodes. If the graph has cycles, strongly connected components or a dedicated fixed-point model must be handled; do not apply the DAG algorithm directly.

You must also update:
- The node list.
- Downstream input edges.
- Output root references.
- Reverse dependency indexes.
- State/cache ownership if the runtime is running.
- Lineage and tracing metadata if old identities must be preserved.

## 13. In What Order Should Dead Node Elimination and CSE Run?

A common optimization pipeline:

1. Build the graph and identify output/effect roots.
2. Validate schemas, types, and dependencies.
3. Prune nodes not reachable from roots.
4. Canonicalize expressions and merge duplicate pure computations.
5. Optionally perform constant folding or expression simplification if semantics allow.
6. Re-prune nodes that became dead after rewrites.
7. Validate the graph, side effects, and output mappings.
8. Schedule, partition, and allocate resources for the new graph.

Pruning before CSE avoids analyzing already-dead branches. After merging, some old nodes are no longer referenced; a final prune pass cleans up leftover metadata. Exact pass ordering depends on the optimizer, but roots and effect semantics must be preserved throughout.

## 14. Constant Folding and Related Optimizations

Beyond the two main techniques, a graph optimizer can apply several transformations:

- **Constant folding:** precomputing expressions consisting solely of constants.
- **Constant propagation:** propagating constant values through inferable nodes.
- **Identity elimination:** removing neutral operations such as adding 0 if data types allow.
- **Operator fusion:** merging small transforms to reduce intermediate materialization.
- **Projection/filter pushdown:** pushing column selection or filtering closer to the source.
- **Subgraph reuse:** sharing a sub-DAG across multiple outputs.

Example:

~~~text
x = input * 1
y = x + 0
z = 2 * 3
~~~

Within the corresponding arithmetic domain and data types, the optimizer can simplify `x` to `input`, `y` to `input`, and `z` to the constant `6`.

However, overflow, null, floating-point behavior, exceptions, and side effects must be considered. A division by 0 may throw an error; dropping it merely because its result is unused can change behavior if exceptions are part of the contract. The compiler/runtime must specify whether exceptions from dead expressions are observable.

## 15. Cost of Sharing Results

CSE reduces duplicate computation but increases the fan-out of the canonical node. A shared node can become a hotspot.

Consider:
- Cost of computing once versus multiple times.
- Size of the retained result.
- Number of consumers and access patterns.
- Network cost if consumers reside on different workers.
- Backpressure from a slow consumer.
- Ability to materialize results for independent consumer reads.
- Result lifetime and invalidation timing.

A simple heuristic:

~~~text
benefit ≈ (duplicateExecutionsRemoved * computeCost)
          - sharingCost
          - materializationCost
          - coordinationCost
~~~

If a node only performs a small addition yet has a huge output consumed across many machines, sharing may cost more network and storage than recomputing locally. If a node performs an expensive join with a small output, sharing is usually beneficial.

Not every duplicate expression should be merged. An optimizer may keep two separate computation copies when parallelism, locality, or isolation outweighs duplicate cost.

## 16. Shared Nodes, Concurrency, and Backpressure

When multiple consumers read from the same canonical node, the runtime must define how results are distributed:
- One computation produces an immutable result that multiple consumers read concurrently.
- A materialized result is written to storage and consumers read with independent cursors.
- A stream is multicast with a buffer/backpressure policy.
- Each consumer may request separate recomputation if results cannot be shared safely.

A slow consumer can cause a shared stream's buffer to grow. If the runtime uses a single shared queue, one slow consumer can apply backpressure to all branches. If it uses separate queues, memory grows with the number of consumers.

Select the semantics:
- **Broadcast:** every consumer receives the same elements.
- **Competing consumers:** each element goes to only one consumer.
- **Replayable materialization:** consumers have independent cursors.
- **Bounded multicast:** bounded buffers with a policy when a consumer falls too far behind.

CSE decides to share computation; the runtime must still design proper fan-out and flow control.

## 17. Dynamic Graphs and Data-Driven Execution Conditions

A graph can change based on configuration or data:
- A branch is created only when a feature flag is enabled.
- A query selects columns per request.
- A node selects a model per tenant.
- A workflow generates a subgraph at runtime.

If the optimizer prunes based on a temporary condition value, it may delete a branch needed on a subsequent run. Two approaches:
- Optimize a specialized graph tied to a specific execution/config snapshot.
- Keep the general graph and only select branches during evaluation.

Each specialized graph must be tagged with the config/version it was optimized against. When a feature flag, schema, or policy changes, create a new graph version and do not reuse the old version's canonical cache.

Dynamic dependencies also affect CSE: two nodes may be equivalent only on an active branch. If the dependency set changes, signatures and canonical mappings must be recomputed safely.

## 18. Stateful Nodes, Nondeterminism, and Optimization Boundaries

Do not CSE two stateful operators just because they share the same name and inputs. Two operators may own separate state, separate timers, separate checkpoint identities, or different processing histories.

Examples:
- Two aggregate windows with the same key but different window boundaries.
- Two dedup nodes with different retention periods.
- Two retry operators with independent counters and backoff state.
- Two random nodes that must generate independent samples.
- Two HTTP requests that may return different responses.

Some stateful computations can be shared if the framework proves identical state semantics, key spaces, versions, and lifecycles. That is an advanced optimization, not pure expression CSE.

Safe boundaries:
- Prefer CSE for pure, deterministic computations.
- Stateful nodes require an equivalence proof covering state schema/lifecycle.
- Side-effect nodes must not be merged if reducing execution counts changes behavior.
- Nondeterministic nodes must remain separate or receive seeds/snapshots as explicit inputs.

## 19. Optimizing Distributed Graphs

In a distributed graph, two identical computations may reside on different workers. Merging them can save CPU but introduce network transfers or shared-service bottlenecks.

Questions to evaluate:
- Do both nodes' inputs have the same partition and source version?
- Which worker hosts the canonical result?
- How often must remote consumers pull results over the network?
- Does the materialized result need replication?
- Does sharing increase latency due to remote dependencies?
- If the canonical worker fails, which node owns state and checkpoints?
- Does a new topology version still reference the old canonical node?

A distributed optimizer can prioritize local CSE within the same worker first, then consider global CSE when compute savings exceed network and coordination costs. Dead node elimination must also account for outputs on other workers and side effects routed across the graph.

## 20. Java 17 Example: Pruning Dead Nodes and Merging Repeated Computations

The example below models a small DAG. The graph has two identical multiplications producing `subtotal`, an unused debug branch with no consumer, and an `audit` node with a side effect. The optimizer will:
1. Keep nodes backward-reachable from outputs and side-effect roots.
2. Eliminate the dead debug branch.
3. Merge the two pure `subtotal` computations sharing the same inputs and configuration.
4. Rewrite downstream so `summary` uses the canonical `subtotal` node.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class GraphOptimizationDemo {
    static final class Node {
        final String id;
        final String op;
        final String configKey;
        final List<Node> inputs;
        final boolean pure;
        final boolean sideEffect;

        Node(String id, String op, String configKey,
             List<Node> inputs, boolean pure, boolean sideEffect) {
            this.id = id;
            this.op = op;
            this.configKey = configKey;
            this.inputs = List.copyOf(inputs);
            this.pure = pure;
            this.sideEffect = sideEffect;
        }
    }

    record Graph(List<Node> nodes, List<Node> outputs) {
        Graph {
            nodes = List.copyOf(nodes);
            outputs = List.copyOf(outputs);
        }
    }

    record Signature(String op, String configKey, List<String> inputIds) {}

    static Graph pruneDeadNodes(Graph graph) {
        Set<Node> live = Collections.newSetFromMap(new IdentityHashMap<>());
        Deque<Node> worklist = new ArrayDeque<>(graph.outputs);

        // Side effects are observable roots even if not connected to a data output.
        for (Node node : graph.nodes) {
            if (node.sideEffect) {
                worklist.addLast(node);
            }
        }

        while (!worklist.isEmpty()) {
            Node current = worklist.removeFirst();
            if (!live.add(current)) {
                continue;
            }

            // Traverse backward from consumer to all dependencies.
            worklist.addAll(current.inputs);
        }

        List<Node> kept = graph.nodes.stream()
                .filter(live::contains)
                .toList();

        return new Graph(kept, graph.outputs);
    }

    static Graph mergeCommonSubexpressions(Graph graph) {
        Map<Node, Node> canonical = new IdentityHashMap<>();
        Map<Signature, Node> interned = new LinkedHashMap<>();
        List<Node> rewrittenNodes = new ArrayList<>();

        // graph.nodes must be provided in topological order.
        for (Node original : graph.nodes) {
            List<Node> rewrittenInputs = original.inputs.stream()
                    .map(input -> canonical.getOrDefault(input, input))
                    .toList();

            Node rewritten = new Node(
                    original.id,
                    original.op,
                    original.configKey,
                    rewrittenInputs,
                    original.pure,
                    original.sideEffect
            );

            if (original.pure && !original.sideEffect) {
                List<String> inputIds = rewrittenInputs.stream()
                        .map(node -> node.id)
                        .toList();

                Signature signature = new Signature(
                        original.op,
                        original.configKey,
                        inputIds
                );

                Node existing = interned.get(signature);
                if (existing != null) {
                    canonical.put(original, existing);
                } else {
                    interned.put(signature, rewritten);
                    canonical.put(original, rewritten);
                    rewrittenNodes.add(rewritten);
                }
            } else {
                // Source, stateful, or effectful nodes keep their own identity.
                canonical.put(original, rewritten);
                rewrittenNodes.add(rewritten);
            }
        }

        List<Node> rewrittenOutputs = graph.outputs.stream()
                .map(canonical::get)
                .toList();

        return new Graph(rewrittenNodes, rewrittenOutputs);
    }

    static List<String> ids(List<Node> nodes) {
        return nodes.stream()
                .map(node -> node.id)
                .toList();
    }

    public static void main(String[] args) {
        Node price = new Node(
                "price", "SOURCE", "decimal-v1",
                List.of(), false, false);
        Node quantity = new Node(
                "quantity", "SOURCE", "integer-v1",
                List.of(), false, false);
        Node taxRate = new Node(
                "taxRate", "SOURCE", "decimal-v1",
                List.of(), false, false);

        Node subtotalA = new Node(
                "subtotalA", "multiply", "decimal-scale-2",
                List.of(price, quantity), true, false);
        Node subtotalB = new Node(
                "subtotalB", "multiply", "decimal-scale-2",
                List.of(price, quantity), true, false);

        Node tax = new Node(
                "tax", "multiply", "decimal-scale-2",
                List.of(subtotalA, taxRate), true, false);
        Node total = new Node(
                "total", "add", "decimal-scale-2",
                List.of(subtotalA, tax), true, false);
        Node summary = new Node(
                "summary", "format-currency", "locale-vi-VN",
                List.of(subtotalB), true, false);

        Node unusedDebug = new Node(
                "unusedDebug", "format-debug", "verbose",
                List.of(price), true, false);
        Node audit = new Node(
                "audit", "audit-write", "ledger-v1",
                List.of(total), false, true);

        Graph original = new Graph(
                List.of(price, quantity, taxRate,
                        subtotalA, subtotalB, tax, total,
                        summary, unusedDebug, audit),
                List.of(total, summary)
        );

        System.out.println("before = " + ids(original.nodes()));

        Graph pruned = pruneDeadNodes(original);
        System.out.println("after prune = " + ids(pruned.nodes()));

        Graph optimized = mergeCommonSubexpressions(pruned);
        System.out.println("after CSE = " + ids(optimized.nodes()));
        System.out.println("outputs = " + ids(optimized.outputs()));

        Node optimizedSummary = optimized.nodes().stream()
                .filter(node -> node.id.equals("summary"))
                .findFirst()
                .orElseThrow();

        System.out.println("summary inputs = "
                + ids(optimizedSummary.inputs));
        System.out.println("audit retained = "
                + optimized.nodes().stream()
                        .anyMatch(node -> node.id.equals("audit")));
    }
}
~~~

Save as **GraphOptimizationDemo.java**, compile with **javac GraphOptimizationDemo.java**, and run **java GraphOptimizationDemo** (Java 17 or later). Expected output:

~~~text
before = [price, quantity, taxRate, subtotalA, subtotalB, tax, total, summary, unusedDebug, audit]
after prune = [price, quantity, taxRate, subtotalA, subtotalB, tax, total, summary, audit]
after CSE = [price, quantity, taxRate, subtotalA, tax, total, summary, audit]
outputs = [total, summary]
summary inputs = [subtotalA]
audit retained = true
~~~

**How to read the example:**
- The initial graph has an `unusedDebug` branch that does not reach any output and produces no side effect; this node is removed.
- `audit` is not connected to a data output, yet it is kept because it is a side-effect root.
- `subtotalA` and `subtotalB` share the same operator, configuration, and canonical inputs, so they are merged.
- `summary` is rewritten to read `subtotalA`; it no longer references `subtotalB`.
- `total` and `summary` remain two independent outputs.

**Limitations:** This example assumes the graph is a topologically sorted DAG, each node has a distinct identity, and configuration is represented by `configKey`. It does not execute data values, manage state/checkpoints, or handle concurrent or distributed graph mutations. A production runtime needs richer signatures, type/schema validation, version management, and lineage/reverse-index updates after rewrites.

## 21. Testing Graph Correctness After Optimization

Do not check only that node counts decreased. You must prove the new graph preserves observable behavior.

Important tests:

1. **Output equivalence:** outputs before and after optimization match for the same inputs/versions.
2. **Dead branch:** unreachable nodes are removed from the graph.
3. **Side-effect preservation:** audit/write/publish roots still exist and keep required ordering.
4. **Shared expression:** two equivalent pure nodes map to the same canonical node.
5. **Config mismatch:** different precision, locale, schema, or UDF versions are not merged.
6. **Input order:** non-commutative operations do not flip dependencies.
7. **Source version:** two different snapshots do not share a cache/node if semantics require separation.
8. **Stateful nodes:** state, timer, and trigger identities are not merged outside contract.
9. **Dynamic branch:** graph specialization does not delete branches needed by other configs/versions.
10. **Cycle:** optimizer rejects or handles SCCs per policy without infinite loops.
11. **Fan-out:** slow consumers do not push shared buffers beyond limits.
12. **Topology rewrite:** output roots, reverse indexes, and lineage all point to the new canonical node.

You can run differential tests: build both the original and optimized graphs with the same input set, then compare outputs and side-effect lists. For floating-point operations, specify exact equality or tolerance; never use tolerance to mask an impermissible transformation.

## 22. Metrics to Evaluate Effectiveness

Track both graph reduction and runtime cost:

| Metric | Meaning |
|---|---|
| Node count before/after | Number of nodes eliminated or merged |
| Edge count before/after | Degree of topology simplification |
| Dead node count | Number of pruned nodes |
| CSE merge count | Number of merged expressions |
| Estimated compute saved | Eliminated duplicate computation cost |
| Actual execution count | Number of times operators actually ran |
| Shared-node fan-out | Number of consumers sharing a node |
| Materialized bytes | Size of shared results |
| Recompute/invalidation count | Changes causing results to be recomputed |
| Optimization time | Cost of running the optimizer |
| Graph build time | Time to construct topology after rewrite |
| End-to-end latency | Impact on actual latency |
| CPU/I/O/network | Resources saved or added |
| Checkpoint size | Impact on state snapshots |

Fewer nodes do not automatically mean a faster pipeline. If CSE places a shared node far from all consumers, network transfer may increase. If pruning requires analyzing a very large graph on every config change, optimizer overhead can be significant. Measure end-to-end on representative workloads.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Pruning solely by data outputs | Deletes necessary audit or side-effect nodes | Add effect roots and control dependencies |
| Checking only whether a node has downstream edges | Keeps dead branches or deletes valid sinks | Backward reachability from roots |
| CSE by operator name | Merges computations with different configs/types | Use full semantic signatures |
| Ignoring source version | Serves results from old snapshots | Include dependency version in signature |
| Merging nondeterministic nodes | Two consumers unintentionally get the same sample/time value | Keep separate or pass seed/time as explicit inputs |
| Merging stateful nodes just for identical code | Mixes state/timer/checkpoint identities | Merge only with an equivalence proof |
| Ignoring side effects when deleting nodes | Loses audits, writes, or messages | Classify purity/effects explicitly |
| CSE on all commutative expressions | Changes rounding or overflow semantics | Use type-specific mathematical metadata |
| Sharing nodes too broadly | Increases network, fan-out, and backpressure | Evaluate locality and cost |
| Failing to rewrite output references | Consumers still point to old nodes | Rewrite all edges and roots |
| Failing to update reverse indexes/lineage | Wrong invalidation or tracing | Update metadata alongside graph rewrites |
| Optimizing a running graph without a barrier | Old callbacks run after node disposal | Use safe points and a lifecycle protocol |

## 24. Graph Optimization Process

When implementing an optimizer, follow these steps:

1. **Identify roots:** Which outputs, sinks, side effects, timers, and state transitions must be preserved?
2. **Build dependency graph:** How are node inputs, outputs, control/effect edges, and graph version modeled?
3. **Validate:** Are types, schemas, cycle policies, and operator semantics valid?
4. **Prune:** Traverse backward from roots and eliminate unreachable nodes.
5. **Build signatures:** Operator, canonical inputs, config, types, schemas, source versions, and purity.
6. **CSE:** Merge only equivalent computations permitted to be shared.
7. **Rewrite:** Update downstream edges, output roots, lineage, and reverse indexes.
8. **Re-prune:** Clean up nodes that became dead after rewrites.
9. **Validate result:** Verify side effects, ordering, state ownership, and output contracts remain intact.
10. **Plan execution:** Choose locality, fan-out, materialization, and backpressure policies.
11. **Measure:** Compare graphs/runtime before and after on real workloads.
12. **Version:** Tag the graph plan with config/schema/code versions for rollback and to avoid mixing caches.

A reliable optimizer must prioritize correctness over performance gains. If two nodes cannot be proven equivalent or a node cannot be proven unobservable, keeping the original graph is the safe choice.

## 25. Practice Exercise

A reporting pipeline has the graph:

~~~mermaid
flowchart LR
    A["orders"] --> N["normalize"]
    N --> S1["sum by region"]
    N --> S2["sum by region"]
    S1 --> R["revenue output"]
    S2 --> D["dashboard output"]
    N --> X["debug formatter"]
    X --> Z["disabled debug sink"]
    S1 --> L["audit write"]
~~~

Requirements:
- Both `revenue output` and `dashboard output` are enabled.
- `disabled debug sink` is disabled.
- `audit write` must execute.
- The two `sum by region` nodes use the same input snapshot, same timezone, and same decimal configuration.

**Questions:**

1. Which nodes are observable roots?
2. Are `debug formatter` and `disabled debug sink` eliminated?
3. Is `audit write` eliminated because it produces no data output?
4. Can the two `sum by region` nodes be CSE-merged? What conditions are required?
5. After CSE, which node should `dashboard output` connect to?
6. If the two `sum` nodes read two different source versions, can they be merged?
7. If a `sum` node records a mandatory metric per consumer, what must be considered before merging?
8. If the shared `sum` node has one slow consumer, what runtime policy is needed?

**Suggested Answers:**

1. `revenue output`, `dashboard output`, and `audit write` are the roots to keep.
2. Yes. The debug branch has no root and produces no side effect that needs preservation.
3. No. `audit write` is an effect root; its upstreams must also be kept.
4. Yes, provided they share the same operator, canonical inputs, source snapshot/version, decimal semantics, timezone/config, and pure computation.
5. `dashboard output` is rewritten to use the canonical `sum` node also used by `revenue output`.
6. No. The two computations read different snapshots and are therefore not equivalent.
7. Metrics are an observable side effect. If each consumer must emit its own metric, keep the effects separate or decouple metrics from the shared computation.
8. Bounded buffers, a multicast/backpressure policy, cancellation, and retained-result limits so a slow consumer does not cause unbounded memory growth.

### Key Takeaways

**Dead node elimination removes work that cannot affect required outputs or side effects; CSE merges equivalent pure computations over the same dependencies and configuration.** Start pruning from observable roots, retain necessary effects/states/timers, then use complete signatures to find duplicate expressions. After merging, rewrite all edges and output references, and verify versions, fan-out, backpressure, and state semantics. A smaller graph only matters when outputs and side effects remain correct while end-to-end execution cost actually drops.
