# Dependency Tracking Between Input Data and Results

In dataflow, a result is often produced from multiple inputs and intermediate results. When an input changes, the system needs to know which results are affected in order to update them. Recomputing the entire pipeline after every change can be very expensive. Updating only the node that receives the data directly while skipping downstream dependent nodes leaves results inconsistent.

**Dependency tracking** is the recording of relationships between data, computations, and the results derived from them. Using these relationships, the system can propagate change notifications through the graph, invalidate stale results, and recompute only what is necessary.

This lesson belongs to the **Incremental Computation** chapter of the DATAFLOW_PROGRAMMING module. The focus is on modeling the dependency graph, storing forward and reverse dependencies, detecting the affected region, choosing when to recompute, handling dynamic dependencies, and maintaining consistency when data changes continuously or is processed in a distributed manner.

## 1. Why Track Dependencies?

Consider an invoice total calculation:

~~~text
subtotal = price * quantity
tax      = subtotal * taxRate
total    = subtotal + tax
~~~

The `total` result depends on `subtotal` and `tax`; `subtotal` depends on `price` and `quantity`; `tax` depends on `subtotal` and `taxRate`.

~~~mermaid
flowchart LR
    P["price"] --> S["subtotal"]
    Q["quantity"] --> S
    S --> T["tax"]
    R["taxRate"] --> T
    S --> O["total"]
    T --> O
~~~

If `price` changes, `subtotal`, `tax`, and `total` can all change. `quantity` and `taxRate` did not change, yet `tax` is still indirectly affected through `subtotal`.

If the system does not store dependency relationships, it may have to:
- Recompute every node in the graph, including unrelated branches.
- Rely on application code to manually remember which nodes to update.
- Miss indirectly dependent results.
- Keep stale cache entries after inputs have changed.
- Not know which outputs must be re-emitted downstream.

Dependency tracking provides structured information to handle these situations.

## 2. Dependency Graph: Which Node Depends on Which?

A dependency graph is usually a directed graph. If result B needs value A to compute, we represent an edge:

~~~text
A -> B
~~~

The edge follows the direction of data or dependency flow: A is upstream, B is downstream. A node can have multiple dependencies; an input node can affect multiple results.

In the invoice example:
- price -> subtotal
- quantity -> subtotal
- subtotal -> tax
- taxRate -> tax
- subtotal -> total
- tax -> total

Two important perspectives:

**Forward dependencies:** which nodes does a node need to compute its result? For example, `total` needs `subtotal` and `tax`.

**Reverse dependencies (dependents):** if a node changes, which nodes need to be re-evaluated? For example, `subtotal` affects `tax` and `total`.

| Relationship | Question | Usage |
|---|---|---|
| Dependencies | Where does this node read data from? | Compute upstream first |
| Dependents | Who is affected if this node changes? | Propagate invalidation/updates |
| Transitive dependencies | Which sources does this node indirectly depend on? | Lineage and impact scope analysis |
| Transitive dependents | Which downstream results can be affected? | Select the region to recompute |

The graph is commonly stored as adjacency lists for efficient traversal. Each node stores its direct dependencies; a reverse index structure stores its direct dependents.

## 3. Direct and Transitive Dependencies

Suppose:

~~~mermaid
flowchart LR
    A["A: input"] --> B["B: normalize"]
    B --> C["C: aggregate"]
    C --> D["D: report"]
    A --> E["E: audit"]
~~~

Direct dependencies:
- B depends on A.
- C depends on B.
- D depends on C.
- E depends on A.

If A changes, the direct dependents are B and E. However, the transitive affected region also includes C and D via the chain A → B → C → D.

A system can store direct edges and traverse the graph when changes occur. This avoids storing every transitive dependency pair, which could cause metadata to grow rapidly. For very large graphs or repeated impact queries, a reachability index or affected-region cache can be added, though it must be updated whenever topology changes.

Do not confuse:
- **Direct dependent:** a node receiving a direct edge from the changed node.
- **Transitive dependent:** a node with a path from the changed node to it.
- **Unrelated node:** no dependency path from the changed node, so it needs no invalidation due to that change alone.

## 4. Tracking Changes with a Reverse Dependency Index

When an input changes, the system usually needs to walk in the direction opposite to computation lookup: from the changed source to downstream results.

A basic invalidation algorithm:

~~~text
invalidate(source):
    queue = dependents[source]
    visited = empty set

    while queue is not empty:
        node = queue.removeFirst()

        if node already in visited:
            continue

        add node to visited
        mark node DIRTY
        add dependents[node] to queue
~~~

Either breadth-first or depth-first traversal works. The `visited` set avoids redundant processing when a result has multiple dependency paths from the same source.

For instance, `subtotal` can reach `total` directly and indirectly through `tax`. When `price` changes, `total` may be encountered along both paths. It only needs to be marked dirty once.

The complexity of one invalidation propagation pass is typically O(Va + Ea), where Va and Ea are the number of nodes and edges in the affected region. This cost scales with the affected region rather than necessarily the entire graph.

## 5. Invalidation and Recomputation Are Two Distinct Steps

Dependency tracking does not require recomputing immediately. A common architecture splits the process into two phases:

1. **Invalidate:** mark cached results as no longer trustworthy because a dependency has changed.
2. **Recompute:** when the result is requested or when the scheduler decides, recalculate from the latest dependencies.

~~~mermaid
flowchart TD
    I["Input changes"] --> V["Find reverse dependencies"]
    V --> D["Mark affected nodes DIRTY"]
    D --> Q{"Is result requested now?"}
    Q -->|Yes| R["Recompute upstream first"]
    Q -->|No| W["Keep dirty until needed"]
    R --> C["Cache new result"]
    C --> O["Publish updated output"]
~~~

Nodes can have states such as:
- CLEAN: cache reflects current dependencies.
- DIRTY: one or more dependencies changed; cache is no longer valid.
- COMPUTING: currently being recomputed.
- FAILED: the last computation failed; a retry or error-retention policy applies.

Specific state names depend on the runtime. The critical rule is never to return stale cache as if it were still clean after a dependency has changed.

### Why Not Delete the Cache Immediately?

Keeping the old cache alongside a dirty flag can be useful:
- Old and new results can be compared to emit deltas.
- Stale values can be served while recomputing if the product allows it.
- Output can be checked to see if it actually changed.
- Useful for rollback or auditing.

If consumers require strictly consistent data, dirty nodes must be recomputed before returning results. If stale-while-revalidate is acceptable, it must be clearly advertised that the displayed value may be stale.

## 6. Eager and Lazy Recomputation

After invalidation, the scheduler can recompute immediately or wait until demand arises.

| Strategy | Behavior | Suitable when |
|---|---|---|
| **Eager/push recomputation** | Changes propagate downstream and trigger immediate recomputation | Dashboards need fast updates, outputs must be emitted continuously |
| **Lazy/pull recomputation** | Marks dirty; computes only when a consumer reads or requests | Rapid successive changes, only a subset of results is accessed |
| **Hybrid** | Computes critical outputs immediately, defers low-priority branches | Diverse SLAs or computation costs |

For example, if `price` changes 10 times within 100 ms, eager recomputation may recalculate `subtotal`, `tax`, and `total` 10 times. Lazy recomputation can coalesce the changes and compute only once when a consumer requests the latest value.

In return, lazy evaluation can make the first consumer wait for recomputation. Eager evaluation can generate many outputs and higher sink load. Choose the strategy based on SLAs, computation cost, and output semantics.

## 7. Selective Recomputation Instead of Rerunning the Whole Graph

Suppose a graph has 10,000 nodes, but one input affects only 20 nodes. Dependency tracking enables:
1. Finding the dependent region of the input.
2. Marking those 20 nodes dirty.
3. Preserving caches of independent nodes.
4. On recomputation, traversing the target node's dependencies in valid order.
5. Running formulas only for dirty nodes; clean nodes can reuse their cache.

This reduces CPU and latency for localized changes. However, effectiveness depends on the accuracy of the dependency graph. If a node under-declares a dependency, results can be wrong. If dependencies are over-declared too broadly, the system remains correct, but invalidation spreads too far and erodes incremental benefits.

| Approach | When an input changes | Cost |
|---|---|---|
| Full recomputation | Recompute all nodes | Simple but often expensive |
| Affected-region recomputation | Recompute transitive dependents | Requires dependency metadata |
| On-demand recomputation | Compute only requested dirty nodes and needed upstream nodes | Saves work when many outputs go unread |

## 8. Dependencies Must Be Granular Enough to Detect Changes Accurately

Dependency granularity determines the scope of invalidation.

For example, a node processes the entire `orders` table:
- If declared to depend on the whole table, any row change can mark the node dirty.
- If tracked per partition, changing one partition invalidates only results using that partition.
- If tracked per key, only a single account's aggregate needs updating.

| Granularity | Advantages | Trade-offs |
|---|---|---|
| Entire dataset | Low metadata, easy to manage | Broad invalidation |
| Partition/shard | Balances accuracy and overhead | Requires partition mapping |
| Key/record | Highly localized updates | Large metadata, high cardinality |
| Field/column | Useful for projections and query plans | Requires tracking detailed schema and lineage |

Finer-grained dependencies are not always better. Per-record tracking can introduce more metadata and update overhead than the computation saved. Choose granularity suited to data size and query patterns.

## 9. Dynamic Dependencies: Dependencies Can Change Based on Data

A computation may read only one branch depending on input:

~~~text
if mode == "fixed":
    result = fixedRate * amount
else:
    result = marketRate * amount
~~~

If `mode` is `fixed`, the current result depends on `fixedRate`, not necessarily `marketRate`. When `mode` switches to `market`, the actual dependency set changes as well.

There are two strategies:
- **Static over-approximation:** always declare both `fixedRate` and `marketRate` as dependencies. Simple and safe, though it can cause unnecessary invalidations.
- **Dynamic dependency tracking:** record the nodes actually read during the latest evaluation, then replace the dependency set after recomputation.

Dynamic tracking makes recomputation more precise but adds complexity:
1. Start an evaluation and create a new dependency set.
2. Each time another node is read, record the edge.
3. When evaluation succeeds, replace the old dependency set with the new set.
4. Update the reverse index accordingly.
5. If a dependency changes during evaluation, check versions and rerun as needed.

Old dependencies must be retained until the new computation completes validly. Removing old edges too early when computation fails can cause the system to lose needed invalidation paths.

## 10. Topology Changes and Dependency Graph Management

A dependency graph does not change only when input values change. A new configuration or schema can change the edges themselves.

For example, a report previously computed from tables A and B; a new version adds table C. When changing topology:
- Update the node's dependency set.
- Remove unused old reverse edges.
- Add new reverse edges.
- Mark the node and downstream nodes dirty.
- Check for cycles if the model requires a DAG.
- Update the topology version so outputs do not mix across two configurations.

If a node is removed, clean up both incoming and outgoing edges, caches, timers, subscriptions, and related state. Deleting the node only from the main map can leave dangling reverse references causing memory leaks or spurious invalidations.

A topology change should have a clear commit boundary: consumers should not observe half of the old graph and half of the new graph.

## 11. Cycles and Non-DAG Dependency Graphs

Many incremental computation systems require a DAG for a clear topological evaluation order. However, some dataflows have feedback or iterative calculations containing cycles.

For example:

~~~mermaid
flowchart LR
    A["State k"] --> B["Transform"]
    B --> C["State k+1"]
    C -->|"Feedback"| A
~~~

If the graph has a cycle, invalidation traversal can still terminate thanks to the `visited` set, but naive recursive recomputation can loop infinitely or encounter undefined state.

There are three common ways to handle cycles:
- **Forbid cycles:** validate the graph upon dependency registration and reject cyclic configurations.
- **Break feedback with iteration boundaries/delays:** each round uses the state or token from the previous round, creating clear version boundaries.
- **Fixed-point evaluation:** repeat computation until state converges according to a defined stopping condition.

Never accidentally permit cycles in an engine that assumes a DAG. If fixed-point iteration is required, define convergence, iteration limits, tolerance, side effects, and non-convergence handling.

## 12. Versioning: Knowing Which Inputs Produced a Result

Marking dirty is helpful, but in concurrent environments, a node's dependencies can change while it is being computed.

For example:
1. `total` starts computing from `price` version 4.
2. During computation, `price` updates to version 5.
3. The older computation finishes afterward.
4. If the old result overwrites the cache without checking versions, the cache may appear fresh despite being based on stale input.

One solution is tagging with versions/generations:
- Each input or node has a version that increments on change.
- Each evaluation records the versions of dependencies read.
- Before committing the result, verify versions still match those at the start.
- If a dependency changed, discard the result or mark dirty again and recompute.

~~~text
start evaluation:
  capturedVersions = versions(dependencies)

compute result

before publish:
  if currentVersions != capturedVersions:
      discard result and retry
  else:
      publish result with capturedVersions
~~~

A version can be a monotonic counter within a process, a per-partition epoch, or a source offset/sequence. In distributed systems, version scope and commit ordering must be defined; some systems use snapshot isolation or transactions to guarantee consistency.

## 13. Dependency Tracking in Distributed Systems

When nodes reside across multiple workers or services, dependency metadata can also be distributed. A change in one partition must notify downstream operators depending on that partition.

Issues to solve:
- **Routing:** invalidation notifications reach the owner of the dependent.
- **Ordering:** invalidation for a newer version is not overwritten by a delayed older notification.
- **Deduplication:** a node with multiple dependency paths from the same source only needs to process a given version once.
- **Failure recovery:** if a downstream worker is offline, invalidations must be persisted or rebuilt after restart.
- **Topology version:** messages must carry the appropriate graph version.
- **Backpressure:** invalidation bursts must not create unbounded queues.

One implementation is emitting change events carrying `sourceId`, `sourceVersion`, `partition`, and `topologyVersion`. Downstream uses sequence/version to drop stale notifications and coalesce multiple changes into the latest recomputation when semantics permit.

To guarantee no invalidation is lost, store a durable change log or combine checkpoints with offsets. A lost invalidation signal can leave stale cache indefinitely if no supplementary version check exists.

## 14. Incremental Updates via Deltas vs. Invalidate-Then-Recompute

Dependency tracking answers "which results are affected?" It does not dictate how to update the result.

Two common directions:

**Invalidate + recompute:** mark the node dirty and rerun the formula from current data. Simple, suitable when formulas recompute quickly.

**Delta propagation:** propagate the changed portion through the graph and update results using deltas. For instance, current total is 100; a new record has value +5, so the new total is 105 without scanning all inputs.

~~~text
oldTotal = 100
inputDelta = +5
newTotal = oldTotal + inputDelta = 105
~~~

Delta propagation can be faster, but must handle:
- Inserts, updates, and deletes.
- Duplicate/replayed deltas.
- Delta ordering.
- Retractions when old data is modified.
- State needed to invert a change.
- Numerical precision errors and non-invertible operations.

For `sum`, deltas are straightforward. For `min`, if the smallest element is deleted, knowing only the old `min` is insufficient to find the next `min`; auxiliary structures or recomputation are needed.

Dependency tracking and delta propagation can be combined: the graph identifies affected nodes, and deltas specify the changes to propagate.

## 15. Java 17 Example: Dependency Tracking and Selective Recomputation

The example below builds a small DAG for invoice calculation. The engine stores forward dependencies, reverse dependencies, caches, and dirty flags. When `price` changes, it marks affected downstream results; when `total` is requested, only the necessary dirty nodes are recomputed.

~~~java
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;

public class DependencyTrackingDemo {
    static final class Engine {
        // Node -> nodes it needs to compute.
        private final Map<String, Set<String>> dependencies = new HashMap<>();

        // Node -> nodes that depend on it.
        private final Map<String, Set<String>> dependents = new HashMap<>();

        private final Map<String, Double> values = new HashMap<>();
        private final Map<String, Function<Map<String, Double>, Double>>
                formulas = new HashMap<>();
        private final Set<String> dirty = new HashSet<>();
        private final Set<String> evaluating = new HashSet<>();

        void defineInput(String name, double value) {
            if (formulas.containsKey(name)) {
                throw new IllegalArgumentException(
                        name + " is already a computed node");
            }

            dependencies.putIfAbsent(name, new HashSet<>());
            Double oldValue = values.put(name, value);

            if (oldValue == null || Double.compare(oldValue, value) != 0) {
                invalidateDependents(name);
            }
        }

        void defineComputed(
                String name,
                Set<String> requiredInputs,
                Function<Map<String, Double>, Double> formula) {

            for (String dependency : requiredInputs) {
                if (!dependencies.containsKey(dependency)) {
                    throw new IllegalArgumentException(
                            "Undefined dependency: " + dependency);
                }
            }

            // Remove old reverse edges before replacing dependency set.
            Set<String> oldDependencies =
                    dependencies.getOrDefault(name, Set.of());
            for (String oldDependency : oldDependencies) {
                Set<String> oldDependents = dependents.get(oldDependency);
                if (oldDependents != null) {
                    oldDependents.remove(name);
                }
            }

            Set<String> newDependencies = new HashSet<>(requiredInputs);
            dependencies.put(name, newDependencies);
            formulas.put(name, formula);

            for (String dependency : newDependencies) {
                dependents.computeIfAbsent(
                        dependency, ignored -> new HashSet<>()).add(name);
            }

            dirty.add(name);
            invalidateDependents(name);
        }

        void setInput(String name, double value) {
            if (formulas.containsKey(name)) {
                throw new IllegalArgumentException(
                        "Cannot directly set computed node: " + name);
            }
            defineInput(name, value);
        }

        private void invalidateDependents(String source) {
            var queue = new ArrayDeque<>(
                    dependents.getOrDefault(source, Set.of()));
            Set<String> visited = new HashSet<>();

            while (!queue.isEmpty()) {
                String current = queue.removeFirst();
                if (!visited.add(current)) {
                    continue;
                }

                if (formulas.containsKey(current)) {
                    dirty.add(current);
                }

                queue.addAll(
                        dependents.getOrDefault(current, Set.of()));
            }
        }

        double evaluate(String name) {
            Function<Map<String, Double>, Double> formula =
                    formulas.get(name);

            if (formula == null) {
                Double input = values.get(name);
                if (input == null) {
                    throw new IllegalArgumentException(
                            "Node has no value: " + name);
                }
                return input;
            }

            if (!dirty.contains(name) && values.containsKey(name)) {
                return values.get(name);
            }

            if (!evaluating.add(name)) {
                throw new IllegalStateException(
                        "Dependency cycle detected at " + name);
            }

            try {
                Map<String, Double> inputValues = new HashMap<>();
                for (String dependency :
                        dependencies.getOrDefault(name, Set.of())) {
                    inputValues.put(dependency, evaluate(dependency));
                }

                double result = formula.apply(Map.copyOf(inputValues));
                values.put(name, result);
                dirty.remove(name);
                return result;
            } finally {
                evaluating.remove(name);
            }
        }
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        engine.defineInput("price", 10.0);
        engine.defineInput("quantity", 3.0);
        engine.defineInput("taxRate", 0.10);

        engine.defineComputed(
                "subtotal",
                Set.of("price", "quantity"),
                values -> {
                    double result =
                            values.get("price") * values.get("quantity");
                    System.out.println("compute subtotal = " + result);
                    return result;
                });

        engine.defineComputed(
                "tax",
                Set.of("subtotal", "taxRate"),
                values -> {
                    double result =
                            values.get("subtotal") * values.get("taxRate");
                    System.out.println("compute tax = " + result);
                    return result;
                });

        engine.defineComputed(
                "total",
                Set.of("subtotal", "tax"),
                values -> {
                    double result =
                            values.get("subtotal") + values.get("tax");
                    System.out.println("compute total = " + result);
                    return result;
                });

        System.out.println("total = " + engine.evaluate("total"));

        System.out.println("-- update price --");
        engine.setInput("price", 12.0);
        System.out.println("total = " + engine.evaluate("total"));

        // No dependency changed: result is served from cache.
        System.out.println("total cached = " + engine.evaluate("total"));
    }
}
~~~

Save as **DependencyTrackingDemo.java**, compile with **javac DependencyTrackingDemo.java**, and run **java DependencyTrackingDemo** (Java 17 or higher). Expected output:

~~~text
compute subtotal = 30.0
compute tax = 3.0
compute total = 33.0
total = 33.0
-- update price --
compute subtotal = 36.0
compute tax = 3.6
compute total = 39.6
total = 39.6
total cached = 39.6
~~~

**How to read the example:**

- `dependencies` stores the upstream nodes a computed node needs.
- `dependents` is the reverse index used to find affected nodes when an input changes.
- `dirty` marks caches needing recomputation.
- `invalidateDependents` traverses all transitive dependents and uses `visited` to avoid duplicate marking.
- `evaluate` computes upstream nodes first; clean computed nodes are served from cache.
- When `price` changes from 10 to 12, `subtotal`, `tax`, and `total` become dirty. When `total` is requested, they are recomputed in dependency order.
- The subsequent `evaluate("total")` call has no changes, so formulas are not rerun.

**Limitations:** the example is a small sequential DAG engine within a single JVM. It detects cycles at evaluation time rather than validating topology beforehand; it lacks race-preventing versions, transactions, persistence, dynamic dependencies, delta propagation, or distributed invalidation. `HashMap` and `HashSet` structures are not protected for concurrent access. A production runtime must synchronize graph mutations, version results, and coordinate checkpoints/commits with sources and sinks.

## 16. Testing Dependency Tracking

Do not test only final values. Both the invalidation region and recomputation counts must be verified.

Cases to include:

1. **Direct dependency:** changing A must mark B dirty if B depends on A.
2. **Transitive dependency:** changing A must mark C dirty via A → B → C.
3. **Unrelated branch:** unrelated node D must not be recomputed.
4. **Multiple paths:** a node depending via two paths is invalidated only once.
5. **No-op update:** setting the same value does not need to propagate changes if semantics permit comparison.
6. **Dependency replacement:** replacing a dependency set must remove old reverse edges and add new ones.
7. **Cycle:** a DAG graph must reject or raise an error when a cycle exists.
8. **Failed recompute:** a formula error must not clear the dirty flag or publish a false fresh cache.
9. **Concurrent update:** an input changing during evaluation must not let a stale result become a clean cache entry.
10. **Recovery:** after restore, dependency metadata and cache versions must align with state/input progress.

Counters inside formulas can verify that a node runs only when dirty. For large graphs, measure invalidated node count, recomputed node count, propagation depth, and latency from input change to output update.

## 17. Observing and Operating a Dependency Graph

Useful metrics:

| Metric | Meaning |
|---|---|
| Node/edge count | Graph size |
| Dependency fan-out | How many direct nodes a source affects |
| Transitive impact size | How many nodes a change can reach |
| Dirty node count | Number of results waiting for recomputation |
| Recompute count/time | Volume and cost of recomputation |
| Cache hit ratio | Ratio of results reusing cache |
| Invalidation lag | Time from input change until all downstream nodes are marked |
| Recompute lag | Time from dirty to new output |
| Cycle detection/errors | Invalid topology or unmodeled feedback |
| Version conflict/retry | Input changed during evaluation |
| Failed dependency notifications | Failed or delayed invalidation notifications |

A node with very high fan-out can trigger an invalidation storm. Multiple changes can be coalesced per source/version, notifications batched, or recomputation deferred, without losing the final required change.

Alert on abnormal graph growth. Dynamic topologies can continuously create nodes/edges without cleaning up old dependencies, causing memory leaks and increasing traversal cost.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only forward dependencies | Hard to find affected downstream nodes | Maintain a reverse dependency index |
| Invalidating only direct nodes | Transitive results remain stale | Traverse all transitive dependents |
| Omitting a visited set | Multi-path nodes processed repeatedly | Deduplicate by node/version |
| Under-declaring dependencies | Stale cache is not invalidated | Track all data actually read |
| Over-declaring dependencies | More recomputation than necessary | Choose appropriate granularity |
| Full recompute after every change | Wastes CPU and increases latency | Invalidate by affected region |
| Eager recompute on every tiny change | Creates a recompute storm | Coalesce, debounce, or use lazy evaluation |
| Changing dependencies without updating reverse index | Invalidation follows stale topology | Update both directions atomically |
| Uncontrolled cycles | Infinite recursive evaluation or non-convergence | Validate DAG or model feedback explicitly |
| Old result commits after new result | Cache version regresses | Version check/CAS or transaction |
| Lost invalidations when worker is offline | Downstream cache stays stale | Durable change log/checkpoint and replay |
| Treating invalidation as a delta | Downstream applies wrong data | Separate dirty signals from delta payloads |

## 19. Dependency Tracking Design Process

When building an incremental node or runtime, define:

1. **Node identity:** how are data, formulas, partitions, and versions identified?
2. **Dependency direction:** do edges represent upstream → downstream or node → inputs?
3. **Reverse index:** what structure locates dependents quickly?
4. **Granularity:** are dependencies at dataset, partition, key, record, or field level?
5. **Invalidation:** how do changes propagate and get deduplicated?
6. **Recompute policy:** eager, lazy, or hybrid?
7. **Cache semantics:** can dirty caches be read stale; when is cache committed?
8. **Dynamic topology:** how are changing dependency sets updated atomically?
9. **Cycle policy:** forbid cycles, isolate feedback, or use fixed-point?
10. **Versioning:** how do you prevent results computed from old inputs overwriting new ones?
11. **Distributed propagation:** how are notifications routed, retried, and replayed?
12. **Delta semantics:** invalidate only, or propagate insert/update/delete deltas?
13. **Recovery:** how are graph metadata, cache, and input progress checkpointed?
14. **Observability:** how do you measure impact size, dirty count, recompute lag, and version conflicts?

A reliable dependency graph must answer two questions: **what data produced this result?** and **when that data changes, which results must be re-evaluated?**

## 20. Applied Exercise

An operational metrics pipeline has the graph:

~~~mermaid
flowchart LR
    A["cpuUsage"] --> C["healthScore"]
    B["errorRate"] --> C
    C --> D["alertLevel"]
    E["regionConfig"] --> D
    B --> F["errorReport"]
~~~

Where:
- healthScore = 100 - cpuUsage * 0.4 - errorRate * 2
- alertLevel depends on healthScore and regionConfig.
- errorReport depends only on errorRate.

**Questions:**

1. If `cpuUsage` changes, which nodes are direct and transitive dependents?
2. If `regionConfig` changes, does `healthScore` need to be recomputed?
3. If `errorRate` changes, which branches are affected?
4. Why is a reverse dependency index needed?
5. If `alertLevel` is being recomputed while `cpuUsage` continues changing, how do you avoid publishing a result based on an old version?
6. If `regionConfig` is read conditionally along one branch, should static or dynamic dependency tracking be used?
7. If `errorReport` is not requested by consumers, what is the benefit of lazy recomputation?

**Suggested Answers:**

1. Direct dependent is `healthScore`; transitive dependent is `alertLevel`.
2. No. `regionConfig` only affects `alertLevel` and is not on `healthScore`'s dependency path.
3. `healthScore`, `alertLevel`, and `errorReport` are all affected; `alertLevel` is indirectly affected via `healthScore`.
4. It enables walking from the changed source to all dependents without scanning every node to see who references that source.
5. Capture dependency versions at the start of evaluation; compare current versions before committing. If changed, discard the old result and recompute.
6. Static dependency is simpler but may over-invalidate; dynamic dependency is more accurate but must update edges safely after a successful evaluation.
7. The node can simply be marked dirty and consume no CPU until a consumer actually requests the report.

### Takeaways

**Dependency tracking tells us which results can be affected by an input change.** Store forward dependencies for upstream computation and reverse dependencies for downstream invalidation propagation; mark dirty first, then choose eager, lazy, or hybrid recomputation. Dependency granularity, dynamic topology, cycle policy, and versioning determine correctness. In distributed systems, invalidations must be propagated durably and in order to avoid keeping stale caches or publishing results computed from outdated inputs.
