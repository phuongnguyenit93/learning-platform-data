# Feedback, Recursive Computation, and Fixed Points

Some dataflow problems cannot be solved simply by passing data through a DAG once and stopping. The output of one step can produce new data for itself or for an earlier group of steps. For example, to find all nodes reachable from a node in a graph, we start from known edges, infer longer paths, and continue using those newly discovered paths to infer even more paths.

This computation has a **recursive** structure: current results participate in generating subsequent results. When no new information is produced, the computation reaches a **fixed point**. In incremental computation, we typically process only the newly generated data in each round instead of recomputing the entire result set. This approach is used in recursive queries, dependency analysis, reachability, permission propagation, build graphs, and many graph algorithms.

This lesson belongs to the **Incremental Computation** chapter of the `DATAFLOW_PROGRAMMING` module. The focus is on fixed-point semantics, monotonicity on lattices, worklists, semi-naive evaluation with deltas, termination conditions, handling inserts/deletes, and implementing transitive closure in Java.

## Learning Objectives

After this lesson, you can:

1. Describe a recursive computation using the iterative operator `X_(n+1) = F(X_n)` and fixed-point condition `F(X*) = X*`.
2. Explain least fixed points on lattices and the role of monotonicity.
3. Convert a recursive loop into a worklist or controlled feedback dataflow.
4. Use deltas / semi-naive evaluation to avoid recomputing old data combinations.
5. Identify termination conditions and recognize when a computation might fail to converge.
6. Distinguish monotonically growing updates (insertions) from data deletions requiring retraction/provenance.
7. Implement transitive closure and measure round counts, delta sizes, and update costs.

## 1. From Feedback to Recursive Computation

A feedback loop in dataflow routes the previous round's output back to the next round's input. When tokens represent a set of known facts, each round can extend that set with newly inferred facts.

For example, given edges `A → B`, `B → C`, and `C → D`. Knowing `A` reaches `B` and `B` reaches `C`, we infer `A` reaches `C`. Using the new result `A → C` together with edge `C → D`, we further infer `A → D`.

```mermaid
flowchart TD
    E["Edge facts"] --> R["Known Reach facts"]
    R --> J["Join Reach(x,y) with Edge(y,z)"]
    J --> N["Derive new Reach(x,z)"]
    N --> U["Union into known facts"]
    U --> C{"Any new fact?"}
    C -->|"Yes"| R
    C -->|"No"| O["Fixed point: output closure"]
```

The graph has a cycle at the orchestration level, yet each round makes progress because the `Reach` set grows incrementally. We do not need Java call-stack recursion for every path; we can use a loop/worklist and delta tokens.

### Recursive Rules for Reachability

Two Datalog-style rules can be written:

```text
Reach(x, y) :- Edge(x, y).
Reach(x, z) :- Reach(x, y), Edge(y, z).
```

The first rule produces direct paths. The second rule extends a known path by one more edge. When no new `(x,z)` pairs appear, the `Reach` relation holds all reachable pairs in the graph.

If `⋈` denotes joining where the path's target vertex matches the edge's source vertex, the closure operator can be written:

\[
F(R)=E\cup(R\Join E)
\]

We seek `R*` such that `F(R*)=R*`, starting from the base relation `R₀=E` and iteratively adding paths until no new pairs remain.

This is an example of **data recursion**: the definition of `Reach` references `Reach` itself, yet execution is structured as progressive loops with a termination condition.

### Function Recursion vs. Data Recursion

Function recursion calls the same function with smaller or modified arguments, such as `factorial(n - 1)`. Data recursion describes a cyclic dependency over relations: data inferred in the previous round is used to infer new data in the next round. Both can describe the same problem, but data recursion usually fits large datasets, distributed execution, parallelization, and incremental updates better.

## 2. What Is a Fixed Point?

Let `X` be the current result set and `F` be the function transforming it. We iterate:

\[
X_{n+1}=F(X_n)
\]

A set `X*` is a **fixed point** if:

\[
F(X^*)=X^*
\]

That means applying another round of computation does not change the result. For reachability, once every derivable path has been added to `Reach`, running the recursive rule again produces no new pairs.

### Least Fixed Point

A function may have multiple fixed points. In recursive queries, we usually want the **least fixed point** (the smallest fixed point under set inclusion): the smallest set containing the base facts and closed under all inference rules.

For sets/relations, the natural ordering is set inclusion:

\[
X \sqsubseteq Y \iff X \subseteq Y
\]

Bottom (`⊥`) is the empty set. With closure operator `F(X)=E ∪ (X ⋈ E)`, we have `F(∅)=E`, so the first round creates base facts. On a finite-height lattice, iterating a monotone function from bottom along an ascending chain stops at the least fixed point. On general lattices, the least fixed point may still exist without necessarily being reached in finitely many rounds; extra conditions such as continuity or an approximation strategy are needed.

### Lattice Intuition

A lattice is a partially ordered value domain where elements have well-defined meets and joins. With powerset lattice `P(U)`, each element is a subset of universe `U`; join is union (`∪`), bottom is the empty set, and the order is `⊆`.

```mermaid
flowchart TD
    B["⊥ = ∅"] --> A["X₁: base facts"]
    A --> C["X₂: base + derived facts"]
    C --> D["X₃: more derived facts"]
    D --> F["X*: no new facts"]
```

The diagram illustrates an ascending chain. Each round keeps the set unchanged or adds information; in finite problems, the chain cannot grow forever when the universe has only finitely many facts.

### Monotone Functions

A function `F` is monotone if:

\[
X \sqsubseteq Y \implies F(X) \sqsubseteq F(Y)
\]

Intuitively: adding input information never invalidates results that could previously be derived. With positive Datalog rules like reachability above, adding edge or reach facts can only keep the derived reach set the same or grow it.

Monotonicity is essential for iterating from bottom toward the least fixed point. It does not by itself imply every loop terminates in finite time; properties of the value domain and ascending chain height also matter.

## 3. Conditions for Iteration to Reach the Least Fixed Point

Monotonicity keeps results moving in one direction on the lattice, but knowing whether the process terminates requires examining the value domain and update rules.

On a finite powerset lattice, if each round only adds new facts without deleting old ones, the number of additions is bounded by the size of the universe. Once no new facts remain, the algorithm stops. For reachability on a graph with `V` vertices, there are at most `|V|²` ordered pairs `(source, destination)`.

In infinite domains or lattices with infinite ascending chains, monotonicity alone cannot guarantee finite-round termination. For example, non-negative integers with `x_(n+1)=x_n+1` are monotone yet have no finite fixed point. Some static analyses use **widening** to force convergence to a safe approximation; numerical algorithms use tolerances, residuals, and iteration limits.

### Conditions to Check

- **Value domain:** is the number of facts/states finite? Are infinite ascending chains possible?
- **Monotonicity:** can adding information cause old results to disappear?
- **Fairness:** is every new fact eventually scheduled for processing?
- **Progress:** does each round generate new information, reduce a measure, or move closer to stopping?
- **Resource bounds:** are memory, rounds, time, and queues bounded?

A runtime may have no active tasks because of deadlock rather than reaching a fixed point. Therefore, termination conditions must rely on **no unprocessed deltas/work items remaining**, not merely on a queue looking momentarily empty.

## 4. Worklist: Processing Only Remaining Work

A simple way to compute a fixed point is rerunning all rules repeatedly until the result set stops changing. However, this recomputes many pairs already processed in prior rounds. A **worklist algorithm** tracks recently changed facts or nodes; when a change occurs, it triggers only computations depending on that change.

```mermaid
flowchart TD
    I["Seed worklist with base facts"] --> P{"Worklist empty?"}
    P -->|"No"| T["Take one pending item"]
    T --> R["Run dependent rules"]
    R --> N["Derive candidate facts"]
    N --> C{"Fact is new?"}
    C -->|"Yes"| S["Insert fact and enqueue dependents"]
    S --> P
    C -->|"No"| P
    P -->|"Yes"| F["Fixed point reached"]
```

General procedure:

1. Seed base facts or initial state into the known set and the worklist.
2. Pop one item from the worklist.
3. Run rules/operators affected by that item.
4. For each derived result, check whether it already exists.
5. Only if it is a new fact, add it to results and enqueue its dependents into the worklist.
6. Once the worklist and all in-flight tasks complete with no new facts, the computation has reached a fixed point.

### Why Deduplicate?

A fact can be derived along multiple paths. Enqueueing an already-known fact repeatedly can cause a worklist to loop infinitely in cyclic graphs. A `seen` set or equivalent structure ensures each fact is scheduled according to the required policy only once.

### Worklists in Dataflow Graphs

For dataflow dependency analysis between nodes, a change at node A can change node B, which then triggers C. The worklist enqueues only affected downstream nodes. This pattern is widely used in compiler dataflow analysis, dependency resolution, and propagation.

## 5. Semi-Naive Evaluation: Computing with Deltas

For recursive queries, an important optimization is **semi-naive evaluation**. Instead of joining the entire known relation with all edges in every round, only the newly generated portion from the previous round is used to produce the next candidates.

Let:

- `E`: input edge set, fixed during the computation.
- `R_i`: full known reach relation after round `i`.
- `ΔR_i`: new reach pairs generated in round `i`.

Initialization:

\[
R_0=E, \qquad \Delta R_0=E
\]

For rule `Reach(x,z) :- Reach(x,y), Edge(y,z)`, compute:

\[
\Delta R_{i+1} = (\Delta R_i \Join E) \setminus R_i
\]

\[
R_{i+1}=R_i \cup \Delta R_{i+1}
\]

Stop when `ΔR_(i+1)` is empty. `ΔR_i ⋈ E` extends only paths newly discovered in the previous round by one edge. Subtracting `R_i` removes already-known pairs so the delta contains only new information.

### Round-by-Round Illustration

Given edges `A→B`, `B→C`, `C→D`:

| Round | New delta | Full Reach after round |
| ---: | --- | --- |
| 0 | `A→B`, `B→C`, `C→D` | `A→B`, `B→C`, `C→D` |
| 1 | `A→C`, `B→D` | Direct edges and length-2 paths |
| 2 | `A→D` | Paths up to length 3 |
| 3 | Empty | No new pairs; fixed point |

```mermaid
flowchart LR
    D0["ΔR₀: direct edges"] --> J1["Extend delta with E"]
    J1 --> D1["ΔR₁: paths of length 2"]
    D1 --> J2["Extend new delta with E"]
    J2 --> D2["ΔR₂: paths of length 3"]
    D2 --> J3["Next delta is empty"]
    J3 --> F["Stop at fixed point"]
```

Semi-naive does not reduce the number of final facts stored if the full transitive closure is required. It reduces redundant work by avoiding re-joining all old facts in every round. With multiple recursive rules, delta formulas are more involved: every recursive relation position must be substituted with its delta so all new combinations are generated without excessive duplication.

## 6. Java Example: Transitive Closure with Deltas

The following Java 17 snippet computes all reachable `(source, destination)` vertex pairs in a directed graph. It initializes `known` with direct edges, then expands only the previous round's `delta` via an adjacency list. Pairs already in `known` are excluded from the new delta.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class IncrementalReachability {
    record Edge(String from, String to) {}
    record Pair(String from, String to) {}

    static Set<Pair> transitiveClosure(Set<Edge> edges) {
        Map<String, Set<String>> outgoing = new HashMap<>();
        Set<Pair> known = new HashSet<>();

        for (Edge edge : edges) {
            outgoing.computeIfAbsent(edge.from(), ignored -> new HashSet<>())
                    .add(edge.to());
            known.add(new Pair(edge.from(), edge.to()));
        }

        // Initial delta consists of direct relationships.
        Set<Pair> delta = new HashSet<>(known);

        while (!delta.isEmpty()) {
            Set<Pair> nextDelta = new HashSet<>();

            // Expand only pairs discovered in the previous round.
            for (Pair path : delta) {
                for (String nextNode : outgoing.getOrDefault(path.to(), Set.of())) {
                    Pair candidate = new Pair(path.from(), nextNode);
                    if (!known.contains(candidate)) {
                        nextDelta.add(candidate);
                    }
                }
            }

            known.addAll(nextDelta);
            delta = nextDelta;
        }

        return Set.copyOf(known);
    }

    public static void main(String[] args) {
        Set<Edge> edges = Set.of(
                new Edge("A", "B"),
                new Edge("B", "C"),
                new Edge("C", "D"),
                new Edge("D", "B"));

        Set<Pair> closure = transitiveClosure(edges);
        closure.stream()
                .map(pair -> pair.from() + " -> " + pair.to())
                .sorted()
                .forEach(System.out::println);
    }
}
```

For the graph above, the closure contains pairs such as `A→B`, `A→C`, `A→D`, `B→B`, `C→C`, and `D→D`. Self-reachability pairs appear because positive-length cycles exist; the algorithm does **not** automatically add `(v,v)` for every vertex. If reflexive transitive closure is needed, seed identity pairs `(v,v)` for every vertex into the base relation.

### Why Does the Loop Terminate?

The graph has finitely many vertices, so at most `|V|²` pairs exist. Each round adds only unseen pairs; already-known pairs never re-enter `nextDelta`. Once no new pairs remain, `delta` is empty and the loop finishes. Cycles in the graph do not cause infinite loops because the result set deduplicates.

### Why Is This Semi-Naive?

Each round iterates only over paths in `delta`, joining them with outgoing edges from `path.to()`. This avoids re-expanding all old paths in every round. The adjacency list also avoids scanning the entire edge set per path. This remains a small example; very large graphs require partitioning, indexing, memory strategies, and appropriate scheduling.

## 7. Incremental Updates When Inputs Change

Computing closure from scratch works when inputs are processed once. If the graph updates continuously, we can retain old results and compute only the affected portion.

### Adding an Edge

Suppose the closure has already been computed for graph `G`, and a new edge `u→v` is added. For reachability, any new path can be formed by combining an existing path ending at `u`, the new edge `u→v`, and an existing path starting from `v`.

Let:

- `Pred(u) = {u} ∪ {x | Reach(x,u)}`: vertices that can reach `u`, including `u` itself.
- `Succ(v) = {v} ∪ {y | Reach(v,y)}`: vertices reachable from `v`, including `v` itself.

Candidate new pairs are the Cartesian product `Pred(u) × Succ(v)`. Insert only pairs not already in the closure. This formula applies to a single edge insertion in reachability; when inserting edge batches or applying multiple rule types, propagate deltas through rules until no new facts remain.

```mermaid
flowchart LR
    P["Pred(u)"] --> X["New edge u → v"]
    X --> S["Succ(v)"]
    P --> C["Cross product"]
    S --> C
    C --> D["Candidate new reach pairs"]
    D --> U["Insert only unseen pairs"]
```

If the new edge creates a cycle, the closure may add self-reach pairs and pairs among vertices in the cycle. The predecessor/successor definitions include `u` and `v` themselves to cover the direct-edge case.

### Deleting an Edge Is Harder Than Adding One

When deleting an edge, a reach pair may remain valid via an alternative path. For example, `A→D` is derived from `A→B→D` and `A→C→D`; deleting `B→D` does not mean `A→D` should be removed if the path through `C` still exists.

Therefore, blindly removing every pair derived from the deleted edge can drop valid results; keeping all old pairs can retain invalid results. Common techniques include:

- **Derivation/provenance tracking:** store which rules/paths support each fact.
- **Support counts:** count derivations supporting a fact; delete only when no valid support remains, though care is needed to avoid infinite counts from cycles or to define suitable semantics.
- **DRed (Delete and Rederive):** over-delete potentially affected facts, then re-derive from remaining valid data.
- **Scoped recomputation:** recompute an affected partition/subgraph when incremental deletion is overly complex.

Not all computations support simple incremental deletion. In the presence of negation, minimum, maximum, top-k, or aggregates, a change can invalidate old results and require retraction/recomputation.

## 8. Monotone vs. Non-Monotone Computation

Monotone computation only adds information along the lattice order. For example, positive reachability: adding edges or reach facts never turns an already-true reach pair false. This favors fixed-point iteration and distributed processing because new results merge via union.

Non-monotone computations may need to retract results when more data arrives or inputs change:

| Operation | Why non-monotone or hard to maintain? | Common handling |
| --- | --- | --- |
| Negation: `not Blocked(x)` | When `Blocked(x)` arrives late, earlier conclusions must be retracted. | Stratification, completion signals, or truth maintenance. |
| `min` / `max` | New values can replace previously emitted extrema. | Retraction/upsert, retain candidates and support updates. |
| Top-k | A better new item can evict an old item from top-k. | Maintain candidate structure and emit changelog. |
| Deletion | Derived facts may become invalid, yet other derivations may exist. | Provenance, DRed, or recomputation. |
| Average | Adding/deleting records changes both sum and count. | Maintain `(sum,count)` pair with signed deltas. |

For an aggregate like average, `(sum, count)` can be maintained instead of storing every value; insertion adds `(+value, +1)` and deletion adds `(-value, -1)`. However, if duplicates exist, identifiers or multiplicities are needed to know exactly which record was deleted.

### Signed Deltas and Retraction

Some incremental systems represent changes with positively/negatively weighted deltas: `+1` inserts a fact, `-1` retracts a fact. Sinks or downstream operators must then understand that results can be modified, not merely appended. Ensure weights/multiplicities never create invalid negative states and that joins/aggregates process deltas consistently.

## 9. Orchestrating Recursion in Graphs and Distributed Systems

A graph with feedback is often decomposed into DAG parts and **strongly connected components (SCCs)**. Nodes inside an SCC can mutually depend in cycles; nodes across distinct SCCs can be ordered topologically via the condensation graph. This perspective identifies which parts must iterate to a fixed point and which need only a single pass.

### Synchronous Rounds

In synchronous iteration, each round reads snapshot `X_n`, computes delta `ΔX_(n+1)`, and passes through a barrier to merge results into `X_(n+1)`. The next round starts only after all tasks of the current round finish. This is easy to reason about and debug, though barriers force fast workers to wait for slow workers.

### Asynchronous Worklist

In asynchronous iteration, a node can execute as soon as relevant dependencies update, without waiting for the whole graph to finish a round. On a finite-height lattice, if each update merges inflationarily (`state := state ⊔ candidate`), every update is eventually processed (fair scheduling), and no deltas are dropped, update ordering may vary while still converging to the same least fixed point. Rule monotonicity alone is insufficient if the runtime permits overwriting state in arbitrary order. For non-monotone computations or order-dependent side effects, this cannot be assumed automatically.

### Detecting Termination in Distributed Systems

In a single process, an empty worklist with no in-flight tasks suffices to conclude work is done. In distributed systems, empty local queues are not enough: messages may be in transit on the network or another worker may be computing and about to emit further deltas. Coordinated termination detection is needed to confirm:

- No worker has running tasks.
- No local queue has pending items.
- No messages/deltas are in-flight.
- No external source is still permitted to inject inputs into the current computation.

If any condition is missed, the system can declare a fixed point prematurely and miss facts arriving later. A watermark or barrier can help finalize progress in some systems, subject to runtime semantics.

### Checkpointing and Recovery

For long-running computations, checkpoints can persist `known`, delta/worklists, input versions, and processing progress. On recovery, state must be restored consistently with acknowledged offsets/messages; if a checkpoint saves `known` while losing unapplied deltas, results will miss facts. If already-applied deltas replay without deduplication, duplicate work or duplicate side effects can occur.

## 10. Distinguishing Fixed Points from Numerical Convergence

Two related but non-identical concepts:

| Set/lattice fixed point | Numerical convergence |
| --- | --- |
| Stops when `F(X) = X`, with no new facts/state under domain equality. | Stops when error/residual falls below tolerance or meets a numerical criterion. |
| Common in Datalog, reachability, compiler analysis, and rule evaluation. | Common in numerical solvers, optimization, and iterative approximation. |
| Can have an exact stopping condition if domain is finite and algorithm deduplicates. | Tolerance depends on scale, precision, and problem conditioning. |
| Monotone finite-height iteration can guarantee finite termination. | Iteration may converge asymptotically without ever reaching exact equality. |

For reachability, the fixed point means no new vertex pairs exist. For Newton-Raphson, the algorithm stops when the delta is sufficiently small; that is a numerical approximation criterion, not exact equality of two floating-point states.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not deduplicating new facts | Cycles make the worklist repeat the same fact | Use set/identity or clearly defined multiplicity semantics. |
| Joining full relations every round | Recomputes many old combinations, inflating cost | Use delta/semi-naive evaluation and join-key indexes. |
| Assuming monotone always terminates | Infinite domains can produce unbounded ascending chains | Verify finite height, widening, or operational bounds. |
| Treating empty local queues as global fixed point | In-flight messages can generate new facts afterward | Use coordinated termination detection. |
| Deleting derived fact when one derivation is removed | Can drop facts still supported by other derivations | Provenance, DRed, or recomputing the affected region. |
| Applying negation over incomplete data | Negative conclusions may flip when late facts arrive | Completion signals, stratification, or retractions. |
| Concurrent mutable state updates | Lost updates and thread-schedule-dependent results | Immutable state, versioning, or partition ownership. |
| Non-idempotent delta retries | Facts or side effects applied multiple times | Delta IDs, checkpoints/offsets, and deduplication. |

## 12. Design Process for Incremental Recursive Computations

1. **Define the data domain:** what are facts/states, and how are equality and lattice ordering defined?
2. **Write base and recursive rules:** specify cyclic dependencies and join keys.
3. **Choose semantics:** set or bag; are duplicates, negation, aggregates, or deletions present?
4. **Choose seed/initial state:** which initial data kicks off the cycle?
5. **Select evaluator:** synchronous rounds, worklist, semi-naive delta, or specialized engine.
6. **Verify progress/termination:** monotonicity, finite height, fairness, and termination detection.
7. **Define incremental updates:** insertions, deletions, retractions, and provenance.
8. **Bound resources:** fact count, queues, memory, iterations, deadlines, and checkpoints.
9. **Measure:** delta size, join cost, worklist depth, iteration count, and time to fixed point.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| `fixedpoint_iterations_total{computation}` | Number of rounds executed. |
| `fixedpoint_delta_facts{computation}` | New facts in the current round. |
| `fixedpoint_known_facts{computation}` | Size of known result set. |
| `worklist_depth{computation}` | Pending items awaiting processing. |
| `worklist_processing_seconds{computation}` | Duration to process worklist items or batches. |
| `incremental_retractions_total{computation}` | Facts retracted due to updates/deletes. |
| `time_to_fixedpoint_seconds{computation}` | Duration from seed/input version until fixed point is confirmed. |

Keep labels to bounded names such as computation, partition, or rule group. Never use high-cardinality node IDs, record IDs, or fact contents as metric labels.

## 13. Self-Check Exercises

**Question 1.** For `F(X) = E ∪ (X ⋈ E)`, what does fixed point `X*` mean in reachability?

**Answer:** `F(X*) = X*`: one more round of extending paths by edges produces no new reach pairs. `X*` is the reachability relation closed under the recursive rule.

**Question 2.** Why does starting from the empty set/base facts with monotone rules help find the least fixed point?

**Answer:** Results grow under set inclusion; each round adds only derived facts. On a finite-height lattice, the ascending chain terminates and yields the smallest set containing seed facts and closed under the rules.

**Question 3.** In semi-naive evaluation, why does the next round expand only `ΔR_i` instead of all of `R_i`?

**Answer:** Old facts were already used in prior rounds. Using deltas focuses on new information, avoiding recomputing many known joins; candidate results are still filtered against `R_i` to retain only new facts.

**Question 4.** A graph has 100 vertices. At most how many ordered reach pairs must be stored in the transitive closure?

**Answer:** `100 × 100 = 10,000` pairs, including `(v,v)` pairs if the graph has cycles. The algorithm adds self-reach pairs only when positive-length paths exist; reflexive closure adds identity pairs separately.

**Question 5.** Why does deleting edge `B→D` not necessarily remove `Reach(A,D)`?

**Answer:** An alternative path `A→C→D` may still exist. Remaining derivations/support must be checked before retracting a reachability fact.

**Question 6.** Is a monotone function over an infinite domain guaranteed to terminate in finitely many rounds?

**Answer:** No. Monotonicity guarantees only order preservation; the domain can have infinite ascending chains. Finite height, widening, bounds, or other convergence conditions are needed.

**Question 7.** In a distributed system, all local queues are empty, yet one delta message is still in transit on the network. Can we declare a fixed point?

**Answer:** No. An in-flight message can produce new facts upon arrival. Termination detection must confirm no tasks, queues, or messages remain active or in transit.

**Question 8.** A rule uses `not Blocked(x)` before the `Blocked` source completes. Why might results have to be retracted?

**Answer:** A late-arriving `Blocked(x)` fact can invalidate an earlier negative conclusion. Completion signals, stratification, or retraction/truth maintenance are needed.

## Takeaways

- **Data recursion** uses known results to derive further results; feedback edges carry facts/state across rounds.
- A **fixed point** is reached when `F(X*) = X*`; no new facts are derived.
- The **least fixed point** is the smallest lattice element containing seed facts and closed under the rules.
- **Monotonicity** keeps information growing in order, yet finite height (or appropriate convergence conditions) is needed to support finite termination.
- A **worklist** processes affected items; **semi-naive evaluation** joins only new deltas to minimize repeated work.
- **Insertions** generally propagate monotonically; **deletions/negation/aggregates** may need provenance, retractions, DRed, or recomputation.
- **Empty queues do not always imply a fixed point** in distributed systems; account for in-flight tasks and messages.
- `known`, `delta`, versions, and checkpoints must recover consistently so replays neither drop nor double-apply updates.

When designing recursive computations, define **the lattice domain, seed facts, delta-generation rules, and no-remaining-work condition**. Then choose a suitable worklist or semi-naive evaluation strategy while defining how insertions, deletions, and recovery work. That gives feedback loops clear semantics capable of scaling from a single process to distributed pipelines.
