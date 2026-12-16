# Dynamic Dependency Graphs and Updating Computation Structure

In a dataflow pipeline, a result is often computed from many intermediate results. When inputs change, the system could recompute the entire pipeline, yet that is wasteful when only a small branch is affected. **Incremental computation** retains previously computed results and updates only the parts depending on changed data.

Difficulty increases when dependency relationships are not fixed. A formula may read source A or source B conditionally; a query may add or drop join branches per configuration; a workflow may spawn new nodes upon discovering extra work. In such cases, the system must update both values and the structure of the dependency graph itself.

This lesson belongs to the **Incremental Computation** chapter of the **DATAFLOW_PROGRAMMING** module. It covers representing dependency graphs, detecting dynamic dependencies, tracking read nodes, removing and adding edges, marking invalidations, recomputing affected subgraphs, cycle detection, managing caches/versions, and coordinating graph updates with schedulers. A Java 17 example illustrates a graph with a conditional branch that rewires its own edges when a selector changes.

## 1. Dependency Graph Model

A computation can be represented as a node; edges indicate which node requires which node's result.

If node C uses the results of A and B, we have:

~~~mermaid
flowchart LR
    A["A: source"] --> C["C: computation"]
    B["B: source"] --> C
    C --> D["D: result"]
~~~

There are two ways to orient edges. In this lesson, edge A → C means **C depends on A**. When A changes, C may need recomputation.

A node typically stores:
- `id`: stable identifier.
- `compute`: function producing a value from dependencies.
- `dependencies`: set of nodes it reads from.
- `dependents`: set of nodes reading its result.
- `value`: cached result.
- `version`: version of the value or update generation.
- `dirty`: whether the current result is still valid.

The graph generally must be a DAG (*directed acyclic graph*) to establish a clear evaluation order. If cycles exist—such as A depending on B and B depending on A—the system needs dedicated semantics such as fixed-point iteration; otherwise, it must detect and reject cycles.

### 1.1. Static Dependency Graphs

In a static graph, the edge set stays fixed throughout the computation lifecycle. For example:

~~~text
price ─┐
       ├─> subtotal ─> tax ─> total
qty ───┘
~~~

When `qty` changes:
1. Mark `subtotal` affected.
2. Mark `tax` and `total` affected.
3. Recompute in dependency order.
4. Keep unrelated branches untouched.

### 1.2. Dynamic Dependency Graphs

In a dynamic graph, the edge set can change based on data, configuration, or execution state.

For example, node `selectedPrice` reads a price from a chosen source:

~~~text
if region == "north":
    selectedPrice = northPrice
else:
    selectedPrice = southPrice
~~~

When `region` switches from `north` to `south`, `selectedPrice`'s dependencies change as well:
- Remove edge `northPrice → selectedPrice`.
- Add edge `southPrice → selectedPrice`.
- Keep edge `region → selectedPrice`.

Updating values alone without updating edges causes future changes in `southPrice` to fail to invalidate `selectedPrice`, or changes in `northPrice` to trigger needless recomputations.

## 2. Why Does Dependency Structure Need to Change?

Dynamic dependencies arise in many situations:

- **Conditional branches:** formulas read only one branch based on feature flags, account types, or configuration.
- **Dynamic queries:** filters, joins, or projections are added or removed on demand.
- **Build graphs:** editing source files alters the set of modules or targets requiring rebuilds.
- **Workflows:** a task spawns child tasks after receiving intermediate results.
- **Reactive UIs:** components subscribe only to data needed by the currently rendered branch.
- **Incremental analysis:** rule engines add or remove dependent rules dynamically.
- **Data lineage:** a transformation changes its input data source or schema.

For example, a report has two calculation modes:
- `basic` mode: reads only revenue.
- `detailed` mode: reads revenue, discounts, and shipping fees.

Switching from basic to detailed must add two dependencies to the graph. Switching back must detach them so changes to those two sources no longer trigger basic report recomputations.

## 3. Value Changes vs. Structural Changes

These two change types can occur separately or simultaneously.

| Change type | Example | Action |
| --- | --- | --- |
| Value change | Product price changes from 10 to 12 | Invalidate current dependents |
| Dependency change | Formula switches from reading A to B | Detach edge A, attach edge B |
| Formula change | Tax calculation formula changes | Mark node and downstream dirty |
| Node lifecycle change | Add or remove a workflow step | Update nodes, edges, and related state |
| Schema/type change | Output type or contract changes | Verify compatibility and possibly rebuild downstream |

A value change does not necessarily alter graph structure. A dependency change might preserve the current output value yet still require updating edges so future changes propagate correctly.

For instance, `selectedPrice` switches its dependency from A to B while A and B both hold 100. Output remains 100; nevertheless, edge A must be removed and edge B added. Otherwise, the graph will react wrongly to subsequent inputs.

## 4. Tracking Dependencies by Observing Reads

A common way to construct dynamic graphs is recording which nodes are read while a computation executes.

Instead of forcing formula authors to declare every edge manually, the runtime supplies a `Reader` object:

~~~text
compute(reader):
    mode = reader.get("mode")

    if mode == "basic":
        return reader.get("revenue")

    return reader.get("revenue")
         - reader.get("discount")
         + reader.get("shipping")
~~~

Each call to `reader.get(id)`:
1. Records `id` into the current computation's observed dependency set.
2. Ensures that node holds a valid value.
3. Returns the value to the computation.

When the computation succeeds, the runtime compares the new dependency set against the old one:

~~~mermaid
flowchart TD
    A["Start computing node N"] --> B["Create empty observedDependencies"]
    B --> C["Formula calls reader.get(X)"]
    C --> D["Record X in observedDependencies"]
    D --> E["Finish formula computation"]
    E --> F["Compare old/new dependencies"]
    F --> G["Detach unused edges"]
    G --> H["Add new edges"]
    H --> I["Commit value and new graph"]
~~~

Only dependencies actually read during a successful evaluation are retained. Untaken conditional branches create no edges.

Formulas should be pure and deterministic with respect to the dependencies read. The runtime may re-run formulas multiple times due to invalidations, retries, or recovery; if a formula sends emails, writes to databases, or executes side effects directly, those actions can repeat. Move side effects to a dedicated stage with appropriate idempotency keys or transactions.

### 4.1. Conditional Reads

Consider the formula:

~~~text
if enabled:
    return sourceA
else:
    return sourceB
~~~

When `enabled=true`, dependencies are `{enabled, sourceA}`. When `enabled=false`, the new dependencies are `{enabled, sourceB}`.

This is the essence of dynamic dependency tracking: **the graph reflects the computation's actual execution path**, not merely the list of all possible inputs.

### 4.2. Nested Reads

If node A reads B and B reads C, A depends directly on B; it does not necessarily need a direct edge to C. Changing C invalidates B, which then invalidates A via edge B → A.

Keeping direct edges aligned with direct reads makes the graph easy to reason about, debug, and prevents adding unnecessary transitive edges.

## 5. Invalidation and Recomputation

When a source changes, the runtime typically does not recompute every node immediately. It marks downstream nodes dirty.

### 5.1. Invalidation

Starting from the changed node, follow `dependents` edges and mark every potentially affected node:

~~~text
invalidate(source):
    queue = dependents(source)

    while queue is not empty:
        node = queue.removeFirst()

        if node is not dirty:
            node.dirty = true
            queue.addAll(dependents(node))
~~~

If a graph has V nodes and E edges, traversing the affected subgraph costs O(Va + Ea), where Va/Ea are the actually affected nodes/edges. This can be far smaller than traversing the whole graph.

### 5.2. Recomputation

When downstream requests a value, the runtime recomputes dirty nodes in dependency order:

~~~text
evaluate(node):
    if node is clean:
        return cachedValue

    for dependency in node.dependencies:
        evaluate(dependency)

    newValue = node.compute(reader)
    commit(newValue)
    mark node clean

    if newValue changed:
        invalidate dependents(node)

    return newValue
~~~

This is lazy recomputation: changes only mark dirty; computation runs when results are requested. Another scheduler may eagerly recompute right after invalidation to minimize latency on the next read.

### 5.3. Dirty Does Not Always Mean Downstream Must Recompute

A dirty node simply means its current cache is untrusted. Upon evaluation:
- If the output changed, downstream must be invalidated.
- If the output did not change, downstream can keep using its cache.
- If dependencies changed while output stayed the same, the graph must still update the new edges.

Comparing outputs requires clear semantics. For large objects, use equality, content hashes, or source versions; never rely on reference identity if objects are mutable.

## 6. Safe Edge Updates

Suppose node N's old dependencies are `{mode, northPrice}` and new dependencies are `{mode, southPrice}`.

Compute:
- `removed = oldDependencies - newDependencies`.
- `added = newDependencies - oldDependencies`.
- `retained = oldDependencies ∩ newDependencies`.

Then:
1. Verify new nodes exist and are readable.
2. Verify changes introduce no cycles.
3. Remove N from `dependents` of removed nodes.
4. Add N to `dependents` of added nodes.
5. Replace N's dependency set.
6. Commit the output and clean state.

Never remove all old edges before the new computation succeeds. If computation fails mid-way, the old graph remains a valid description of the old output/cache; the runtime can keep the node dirty and retry later.

### 6.1. Commit Graph and Value as One Unit

In single-threaded runtimes, edge and value updates can occur inside one critical section. In multi-threaded runtimes, ensure readers never observe a half-old, half-new graph.

Common techniques:
- Lock around graph mutations and commits.
- Copy-on-write graph snapshots published atomically.
- Graph epochs/versions with optimistic validation.
- Transactions or checkpoint barriers for state and topology.

The choice depends on graph size, update frequency, and latency requirements.

## 7. Cycle Detection When Dependencies Change

A graph that began as a DAG can become cyclic after a formula or conditional branch changes.

For example, initially:
- A depends on B.
- B depends on C.

If C's formula is edited to read A, the graph becomes A → B → C → A.

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

During recursive evaluation, the runtime can maintain the set of nodes currently on the call stack. If a node appears a second time before its prior evaluation completes, a cycle is detected.

Other approaches:
- Check for a path from the new dependency to the updating node before adding an edge.
- Run DFS/Tarjan's algorithm to detect strongly connected components.
- Reject graph mutations that create cycles.

If the system supports fixed-point computation, cycles may have valid semantics, yet lattices, monotonicity, convergence, and iteration caps must be defined. Never assume every cycle can be resolved simply by iterating.

## 8. Topological Scheduling and Affected Subgraphs

After invalidation, the scheduler must recompute nodes in dependency order. If A and B are independent, they can run in parallel; C runs only after both are ready.

~~~mermaid
flowchart TD
    A["A dirty"] --> C["C dirty"]
    B["B dirty"] --> C
    C --> D["D dirty"]
    A --> X["Can run in parallel"]
    B --> X
~~~

A scheduler can:
1. Identify the set of dirty nodes required for the requested output.
2. Collect nodes whose dependencies are already clean or finished.
3. Push them onto a ready queue.
4. Execute independent nodes in parallel.
5. When a node finishes, update in-degrees/readiness of its dependents.
6. Stop when targets are clean or an error occurs.

If dynamic graph structure changes while the scheduler is running, ready queue items should carry the graph epoch. Tasks scheduled under an older epoch may need cancellation or revalidation before committing.

## 9. Node Caches and Versions

A cache entry is valid only if every relevant dependency remains at the version the computation read.

A node can store:
- Output value.
- Node version.
- Each dependency's version at evaluation time.
- Graph epoch or formula version.
- Timestamp/checkpoint if needed.

Validation logic:

~~~text
cacheValid(node):
    for dependency in node.dependencies:
        if dependency.version != node.observedVersion[dependency]:
            return false

    return node.formulaVersion == node.cachedFormulaVersion
~~~

Dirty flags make invalidation fast; dependency versions catch missed changes or validate snapshot consistency. Both can be combined.

### 9.1. Equal Output but Different Dependencies

If a node switches from reading A to B and both hold the same value, downstream need not necessarily rerun. Nonetheless:
- Dependency edges must change.
- Observed dependency versions must update.
- Cache must record the new graph/formula revision.
- Future changes to B must invalidate the node.

This is why comparing outputs alone cannot skip topology updates.

### 9.2. Mutable Values and Corrupt Caches

If a node returns a mutable object that is subsequently mutated in place, equality checks may fail to detect that output changed. Prefer immutable values, defensive copies, or explicitly managed versions/hashes.

## 10. Java 17 Example: Self-Recording Graph That Rewires Dependencies

The following example builds a simple graph:
- `mode` chooses whether to read `left` or `right`.
- `selected` records actual dependencies via `Reader`.
- `total` depends on `selected`.
- When `mode` changes, the graph detaches the old edge and adds the new edge.
- Once a source is no longer a dependency, changes to that source no longer invalidate this branch.

This example runs in a single JVM and serializes graph mutations with `synchronized`. It illustrates the algorithm rather than a complete distributed engine.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DynamicIncrementalGraph {
    @FunctionalInterface
    public interface Reader {
        int get(String nodeId);
    }

    @FunctionalInterface
    public interface Formula {
        int compute(Reader reader);
    }

    private static final class Node {
        final String id;
        Formula formula; // null means source node
        final Set<String> dependencies = new LinkedHashSet<>();
        final Set<String> dependents = new LinkedHashSet<>();
        int value;
        boolean initialized;
        boolean dirty;
        long version;

        Node(String id, Formula formula) {
            this.id = id;
            this.formula = formula;
        }
    }

    private final Map<String, Node> nodes = new LinkedHashMap<>();

    public synchronized void addSource(String id, int initialValue) {
        ensureAbsent(id);
        Node node = new Node(id, null);
        node.value = initialValue;
        node.initialized = true;
        node.version = 1;
        nodes.put(id, node);
    }

    public synchronized void addComputed(String id, Formula formula) {
        ensureAbsent(id);
        Node node = new Node(id, Objects.requireNonNull(formula));
        node.dirty = true;
        nodes.put(id, node);
    }

    public synchronized void replaceFormula(String id, Formula formula) {
        Node node = requireNode(id);
        if (node.formula == null) {
            throw new IllegalArgumentException(id + " is a source");
        }
        node.formula = Objects.requireNonNull(formula);
        node.dirty = true;
        invalidateDependents(id);
    }

    public synchronized void setSource(String id, int newValue) {
        Node node = requireNode(id);
        if (node.formula != null) {
            throw new IllegalArgumentException(id + " is computed");
        }

        if (!node.initialized || node.value != newValue) {
            node.value = newValue;
            node.initialized = true;
            node.version++;
            invalidateDependents(id);
        }
    }

    public synchronized int get(String id) {
        return evaluate(id, new LinkedHashSet<>());
    }

    public synchronized Set<String> dependenciesOf(String id) {
        return Set.copyOf(requireNode(id).dependencies);
    }

    private int evaluate(String id, Set<String> visiting) {
        Node node = requireNode(id);

        if (node.initialized && !node.dirty) {
            return node.value;
        }

        if (!visiting.add(id)) {
            throw new IllegalStateException(
                "Dependency cycle detected at " + id
            );
        }

        try {
            if (node.formula == null) {
                if (!node.initialized) {
                    throw new IllegalStateException(
                        "Source has no value: " + id
                    );
                }
                node.dirty = false;
                return node.value;
            }

            Set<String> observed = new LinkedHashSet<>();
            int nextValue = node.formula.compute(dependencyId -> {
                observed.add(dependencyId);
                return evaluate(dependencyId, visiting);
            });

            // Replace edges only after formula finishes successfully.
            for (String oldDependency :
                    new ArrayList<>(node.dependencies)) {
                if (!observed.contains(oldDependency)) {
                    requireNode(oldDependency).dependents.remove(id);
                }
            }

            for (String newDependency : observed) {
                requireNode(newDependency).dependents.add(id);
            }

            node.dependencies.clear();
            node.dependencies.addAll(observed);

            boolean changed =
                !node.initialized || node.value != nextValue;

            node.value = nextValue;
            node.initialized = true;
            node.dirty = false;

            if (changed) {
                node.version++;
                invalidateDependents(id);
            }

            return node.value;
        } finally {
            visiting.remove(id);
        }
    }

    private void invalidateDependents(String id) {
        ArrayDeque<String> queue =
            new ArrayDeque<>(requireNode(id).dependents);
        Set<String> visited = new HashSet<>();

        while (!queue.isEmpty()) {
            String dependentId = queue.removeFirst();
            if (!visited.add(dependentId)) {
                continue;
            }

            Node dependent = requireNode(dependentId);
            dependent.dirty = true;
            queue.addAll(dependent.dependents);
        }
    }

    private void ensureAbsent(String id) {
        if (nodes.containsKey(id)) {
            throw new IllegalArgumentException(
                "Duplicate node: " + id
            );
        }
    }

    private Node requireNode(String id) {
        Node node = nodes.get(id);
        if (node == null) {
            throw new IllegalArgumentException(
                "Unknown node: " + id
            );
        }
        return node;
    }

    public static void main(String[] args) {
        DynamicIncrementalGraph graph =
            new DynamicIncrementalGraph();

        graph.addSource("mode", 0);
        graph.addSource("left", 10);
        graph.addSource("right", 20);

        graph.addComputed("selected", reader ->
            reader.get("mode") == 0
                ? reader.get("left")
                : reader.get("right")
        );

        graph.addComputed("total", reader ->
            Math.multiplyExact(reader.get("selected"), 2)
        );

        System.out.println("initial=" + graph.get("total"));
        graph.setSource("left", 11);
        System.out.println("after left update=" + graph.get("total"));

        graph.setSource("mode", 1);
        System.out.println("after mode switch=" + graph.get("total"));
        System.out.println(
            "selected dependencies=" + graph.dependenciesOf("selected")
        );

        // left is no longer a dependency of selected.
        graph.setSource("left", 12);
        System.out.println("after unused left update=" + graph.get("total"));

        graph.setSource("right", 21);
        System.out.println("after right update=" + graph.get("total"));
    }
}
~~~

Output:

~~~text
initial=20
after left update=22
after mode switch=40
selected dependencies=[mode, right]
after unused left update=40
after right update=42
~~~

### 10.1. What Happens When `mode` Changes?

Initially:
- `selected` reads `mode` and `left`.
- `total` reads `selected`.

After `mode=1`:
1. `mode` invalidates `selected`.
2. `selected` reruns and reads `mode`, `right`.
3. Runtime detaches edge `left → selected`.
4. Runtime adds edge `right → selected`.
5. `selected` changes value from 11 to 20.
6. `total` is invalidated and recomputed as 40.

When `left` changes from 11 to 12, `selected` no longer depends on `left`, so `total` stays clean at 40. When `right` changes to 21, the graph invalidates `selected` and `total`, yielding 42.

### 10.2. Limitations of the Example

- Node values are `int`; production systems typically need generic types, error values, and schemas.
- `synchronized` simplifies concurrency by locking the graph during computation; slow formulas can block other updates.
- Cycle detection uses the call stack during evaluation; large graphs or bulk updates may require dedicated topology verification algorithms.
- If a formula throws an exception, old edges remain and the node stays dirty; the runtime needs a retry or error reporting policy.
- The example omits node removal, persistence, distributed ownership, cancellation, or parallel schedulers.
- `version` is illustrative; real systems must define whether versions track output, topology, formulas, or graph epochs.

## 11. Updating Nodes and Formulas While the Graph Is Running

Tracking dependencies via reads handles a formula switching branches. However, a runtime may also need to add, remove, or replace formulas.

### 11.1. Replacing a Formula

When a node's formula changes:
1. Increment `formulaVersion`.
2. Mark the node dirty.
3. Invalidate downstream.
4. Run the new formula.
5. Record the new dependencies.
6. Publish outputs only after succeeding.

Do not delete old caches and edges when starting to compile or prepare a new formula. If the new formula fails, the runtime still needs prior state to roll back or leave the graph in an explicit failed state.

### 11.2. Adding a Node

When adding a node:
- Assign a unique ID.
- Determine owner/partition if distributed.
- Validate dependencies the formula may read.
- Register the node under a new graph epoch.
- Allow dependents to observe the node only after valid publication.

### 11.3. Removing a Node

Never delete a node that still has dependents without handling remaining edges. Options:
- Reject deletion while dependents exist.
- Cascade invalidations and mark dependents failed.
- Replace the node with a tombstone or fallback value.
- Update dependent formulas first before deleting.

Choose a policy matching application semantics. Deleting a source node can leave an entire downstream branch without valid values.

## 12. Graph Epochs and Consistent Snapshots

In concurrent environments, a computation may begin on an old graph and finish after the graph changed. Publishing results without checking allows stale results to overwrite newer ones.

One approach uses `graphEpoch`:
- Increment epoch on every structural graph change.
- Tasks record the epoch at start.
- Upon completion, compare the current epoch with the starting epoch.
- If different, validate dependency versions or discard the result and rerun.

~~~text
start:
    epoch = graph.currentEpoch
    dependencyVersions = snapshotVersions(node.dependencies)
    result = compute(snapshot)

commit:
    if epoch changed or dependencies changed:
        discard result
        reschedule node
    else:
        publish result
~~~

Not every graph edit forces every computation to rerun. Dependency version validation can permit committing if the change occurred outside the affected subgraph. However, validation rules must be explicit and avoid ABA bugs: a value changing A → B → A can still carry a new version even when returning to its initial value.

## 13. Incremental Computation in Distributed Environments

When a graph spans multiple workers, both dependencies and ownership must be managed.

### 13.1. Partitioning and Ownership

Partition by node, key, or subgraph. Each node's state needs one authoritative owner for updates. If two workers publish outputs for the same node concurrently, revisions and dependency edges can be overwritten.

### 13.2. Sending Invalidations Over the Network

A changed node can send invalidation messages to dependents on other workers. Messages should carry:
- Node ID.
- New node version.
- Graph epoch.
- Change ID or event ID.
- Partition/owner metadata.

Dependents may receive duplicates or out-of-order messages. Versioning drops stale invalidations, and retry mechanisms recover dropped messages.

### 13.3. Recomputing from Snapshots

If a worker reads dependencies at different times, computation may combine values from inconsistent snapshots. For instance, A is already version 5 while B is still version 4 during a transaction updating both.

If business logic requires consistency, use snapshot isolation, version vectors, barriers, or checkpoint epochs. If only eventual consistency is required, tolerate and observe the convergence window.

### 13.4. Recovering the Graph After a Crash

Recovery state may require:
- Node values and versions.
- Dependency edges or enough data to reconstruct them.
- Formula/schema versions.
- Dirty/invalidation state.
- Graph epoch.
- Scheduler and active task checkpoints.

Edges can be persisted directly or recovered by replaying/re-evaluating formulas to re-observe dependencies. Re-evaluation avoids storing stale topology, yet can be slow and requires compatible input snapshots.

## 14. Failures and Rollback During Graph Updates

A recomputation can fail because:
- A dependency does not exist.
- A formula throws an exception.
- A new cycle emerges.
- Schemas/types are incompatible.
- Timeouts or cancellations occur.
- A worker loses ownership.
- Dependencies changed mid-computation.

A node update transaction should proceed in phases:
1. Read dependency snapshots.
2. Compute new output and new dependency set in a staging area.
3. Validate graph constraints.
4. Validate dependency versions/epoch.
5. Commit edges and output.
6. Emit invalidations downstream.

If steps 2–4 fail, do not publish half of a new graph. Keep the node dirty or transition to a failed state so callers can decide whether to retry, fall back, or fail the workflow.

## 15. Complexity and Optimization

Let V be the number of nodes and E the number of edges.

- Storing the graph as adjacency lists: O(V + E).
- Invalidating the affected subgraph: O(Va + Ea).
- Evaluating one node: depends on its dependency count and formula cost.
- Full-graph topological sort: O(V + E).
- Cycle check via DFS: O(V + E) for the whole graph; can be optimized by checking only newly added edges.
- Rewiring one node: O(d_old + d_new) for old/new dependency counts.

Optimization techniques:
- Invalidate dependents only when outputs/versions actually change.
- Batch multiple source updates and coalesce invalidations.
- Cache dependency read sets.
- Use topological indexes to detect edges that could form cycles.
- Use immutable graph snapshots or copy-on-write for read-heavy workloads.
- Cap fan-out and affected subgraph size.
- Debounce rapid consecutive changes to the same node.
- Prioritize recomputing requested targets instead of the entire dirty graph.

### 15.1. When Does Incremental Computation Not Pay Off?

If nearly all inputs change in every round, the affected subgraph approaches the entire graph. Tracking, versioning, and invalidation overhead can then exceed recomputing from scratch.

Measure:
- Ratio of invalidated nodes to total nodes.
- Number of nodes actually recomputed.
- Cache hit rate.
- Topology update cost.
- Dependency wait time.
- Rate of computations discarded due to epoch/version changes.

## 16. Testing Dynamic Dependency Graphs

Scenarios to test:

| Scenario | What to verify |
| --- | --- |
| Branch A selected then switched to B | Edge A detached, edge B added |
| A and B produce the same output | Output stays the same yet dependencies still update |
| Old source changes after edge detached | Does not invalidate the branch no longer reading it |
| New source changes | Node and downstream are invalidated |
| Formula throws an exception | Partial dependency set is not published |
| Formula introduces a cycle | Runtime detects and rejects or applies fixed-point policy |
| Multiple sources change simultaneously | Invalidations are neither lost nor redundantly multiplied |
| Formula changes while task is running | Old epoch result does not overwrite new graph |
| Dependency is deleted | Dependents follow the delete policy |
| Duplicate invalidation messages | Versioning ensures idempotent handling |
| Worker loses ownership | Stale worker cannot publish results |
| Restart after graph mutation | Topology and caches recover consistently |

Key invariants:
- Every stored edge corresponds to a valid dependency.
- Every dependency has a matching reverse edge in `dependents`.
- No cycles exist if the runtime supports only DAGs.
- Clean nodes hold valid outputs for current dependency/formula versions.
- Changes to nodes no longer depended upon never trigger recomputation on that branch.
- Results from older graph epochs never overwrite newer results.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Updating values without updating edges | Future invalidations are missed or excessive | Track dependencies on every evaluation |
| Keeping edges for all potentially reachable branches | Recomputes many unrelated nodes | Record only dependencies actually read |
| Removing old edges before new formula succeeds | Graph loses consistency on computation errors | Stage dependency sets and commit afterward |
| Comparing only outputs to decide if graph changed | Misses topology updates when outputs match | Compare and commit dependency sets separately |
| Not checking for cycles when adding edges | Scheduler can loop infinitely | DFS/call-stack detection or fixed-point semantics |
| Recomputing entire graph on every input | Wastes CPU and increases latency | Invalidate affected subgraphs |
| Publishing stale task results after graph updates | Cache gets overwritten backward | Graph epoch and dependency version validation |
| Using mutable objects in caches | Fails to detect content changes | Immutable values or versions/hashes |
| Letting multiple workers own one node | Lost updates and inconsistent edges | Ownership and atomic commits |
| Persisting outputs while omitting dependency topology | Recovery causes wrong invalidations | Persist edges/versions or rebuild under control |

## 18. Self-Practice Exercises

**Exercise 1 — Identifying Dynamic Dependencies.**

A formula picks `northPrice` when `region=north`, otherwise `southPrice`. Write the dependency sets for both cases.

*Hint:* `{region, northPrice}` and `{region, southPrice}`.

**Exercise 2 — Invalidation.**

A graph has `A → C`, `B → C`, `C → D`, and `X → Y`. If A changes, which nodes become dirty?

*Hint:* `C` and `D`. `X/Y` are unrelated.

**Exercise 3 — Unchanged Output.**

Node N switches from reading A to B; both hold 100. Why must edges still be updated?

*Hint:* Future changes to B must invalidate N; changes to A must no longer propagate to N.

**Exercise 4 — Cycles.**

A depends on B, B depends on C. If C's formula begins reading A, what must happen?

*Hint:* Detect the cycle before committing the new graph; reject the mutation or apply well-designed fixed-point semantics.

**Exercise 5 — Lazy Recomputation.**

A source changes, yet nobody reads downstream outputs. Must the runtime recompute every node immediately?

*Hint:* Not necessarily. Nodes can be marked dirty and recomputed when outputs are requested, if latency contracts allow.

**Exercise 6 — Graph Epochs.**

A task starts at epoch 10, and the graph advances to epoch 11 before the task completes. Why should the task's result not be published unconditionally?

*Hint:* The task may have used stale dependencies or formulas. Validate dependency versions/epoch before committing or rescheduling.

**Exercise 7 — Dropped Dependencies.**

Node N previously read A and B. After an evaluation, it reads only A. Which reverse edge must change?

*Hint:* Remove N from `B.dependents`, keep N in `A.dependents`, and replace N's dependency set.

## Conclusion

**Dynamic dependency graphs** enable computation structure to adapt based on data, conditions, and workflows. The runtime tracks actually read nodes, compares dependency sets after each successful evaluation, detaches old edges, and adds new edges. When inputs change, invalidation propagates only through the affected subgraph; schedulers recompute required nodes in dependency order.

To keep the graph accurate, separate value changes from topology changes, commit dependency edges together with outputs along a consistent boundary, detect cycles, manage caches/versions, and discard results computed on stale graph epochs. In distributed environments, ownership, snapshot consistency, idempotent invalidations, and topology recovery are just as critical as value recovery. Java 17 demonstrates observing dependencies with `Reader`; production engines must expand this with persistence, concurrency control, scheduling, and appropriate failure policies.
