# Iterative Models, Fixed Points, and Incremental Computation

A simple dataflow pipeline typically follows `source → transform → sink`. Yet many problems cannot be solved in a single pass through the steps: finding all reachable vertices in a graph, propagating access permissions, computing transitive closures, solving iterative equations, or updating results after inputs change. In such cases, new outputs must feed back as **inputs to the next round of computation**.

Three ideas address this class of problems:

- **Iterative dataflow:** repeatedly re-applying a transformation over new state/results until a stopping condition is reached.
- **Fixed point:** a state where applying the transformation again no longer changes the result under the chosen criterion.
- **Incremental computation:** when a small change occurs, recomputing only potentially affected parts instead of recomputing everything from scratch.

This lesson belongs to the **Dataflow Models** chapter of `DATAFLOW_PROGRAMMING`. These concepts connect dependency graph design with scheduling, stream joining, state, backpressure, and distributed execution; they also explain why some problems fit `CompletableFuture` or Reactive Streams while others require runtimes with explicit loop and state support.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the difference between a **single-pass pipeline**, a **feedback loop**, and an **iterative computation graph**.
2. Identify the fixed point of a data-propagation problem, existence conditions, and common termination criteria.
3. Write both a full-recomputation loop and a **delta/worklist** algorithm for graph reachability.
4. Distinguish **iterating to convergence on current data** from **incremental updates when source data changes**.
5. Recognize risks around cycles, duplicate values, deletions, approximate convergence, and distributed termination detection.
6. Read recursive SQL and stateful Java 17 examples connecting theory to implementation.

## 2. Why might dataflow need loops?

### 2.1. Not every dataflow graph is a DAG

In a finite pipeline `A → B → C`, dependencies form a directed acyclic graph (*DAG*): `C` receives `B`'s output, and `B` receives `A`'s output. One implementation runs each node once its inputs are ready.

In iterative computation, the output of one round becomes the input for the next:

```mermaid
flowchart LR
    S["Seed / initial data"] --> U["Current state"]
    U --> T["Update operator"]
    T --> D["New changes"]
    D --> Q{"Converged?"}
    Q -- "No" --> U
    Q -- "Yes" --> O["Stable result"]
```

The diagram above has a **logical feedback edge**. It does not mean the runtime should create an impossible circular dependency like "task A waits for B to finish, and B waits for A to finish". The runtime must break the loop into **rounds (iterations/supersteps)**, process via a **worklist**, or use progress/timestamp tracking for feedback edges.

For instance, one round might consume dataset `Δ_k`, produce `Δ_{k+1}`, and stop when no new items remain. Another approach updates state immediately upon receiving each element. Both execute the same iterative rule, with different ordering and cost profiles.

### 2.2. Three questions to answer before running a loop

| Question | Why must it be defined? | Example |
| --- | --- | --- |
| **What is the loop state?** | Know what gets updated across rounds | Set of reachable vertices `R` |
| **What is the rule for generating new state?** | Defines dependencies and correctness | From reached vertices, follow outgoing graph edges |
| **When does it stop?** | Prevents infinite loops or premature termination | No new vertices discovered, and no work remains in flight |

If a loop only checks "number of running tasks == 0" while data still sits in queues, signals are in transit, or sources haven't finished, convergence detection can be wrong.

## 3. Running example: reachable vertices

Consider a directed graph starting from `A`:

```mermaid
flowchart LR
    A --> B
    A --> C
    B --> D
    C --> D
    C --> E
    D --> B
    E --> F
```

The cycle `B → D → B` can trap an edge-following algorithm **that does not track seen vertices** in an infinite loop. We want to find all vertices reachable from `A` via a path of 0 or more edges (so `A` itself is included).

Notation:

- `V`: set of vertices; `E`: set of directed edges.
- `S = {A}`: starting vertices (*seeds*).
- `succ(X) = {v | there exists u ∈ X such that (u, v) ∈ E}`: outgoing neighbors of vertices in `X`.
- `R`: set of vertices already proven reachable from `S`.

Define the transformation:

\[
F(R)=R\cup S\cup\operatorname{succ}(R)
\]

We initialize `R₀ = S`, then iterate `Rₖ₊₁ = F(Rₖ)`. The union `R ∪ ...` retains discovered vertices, so state only **grows** under set inclusion. On a finite graph, eventually no new vertices remain.

| Round | Known vertices after round `Rₖ` | New vertices for next round | Explanation |
| --- | --- | --- | --- |
| `0` | `{A}` | `{B, C}` | Outgoing from `A` |
| `1` | `{A, B, C}` | `{D, E}` | From `B` and `C`; `D` appears via two paths but is kept once |
| `2` | `{A, B, C, D, E}` | `{F}` | `D → B` already seen; `E → F` is new |
| `3` | `{A, B, C, D, E, F}` | `∅` | No unknown vertices left |

The result is:

\[
R^*=\{A,B,C,D,E,F\},\qquad F(R^*)=R^*
\]

`R*` is a **fixed point** of propagation: another processing round produces no new reachable vertices. Data cycles do **not** cause infinite loops because recording new vertices deduplicates them.

## 4. Fixed points: definition and correctness

### 4.1. Fixed point does not mean "runs only once"

A fixed point of function `F` is a value `X*` satisfying:

\[
F(X^*)=X^*
\]

This describes a **stable state under rule F**, not that a node/operator fires only once. A dataflow node may run many times to drive state progressively toward `X*`.

For instance, any superset containing all vertices reachable from `A` plus some unrelated vertices might also satisfy `F(R)=R ∪ S ∪ succ(R)` depending on the graph. We want the **least fixed point** under `⊆`: the smallest set satisfying the rule and containing the seeds, without adding unproven vertices.

### 4.2. Why does iterating from seeds yield the right answer here?

The state space is the power set `𝒫(V)`, partially ordered by `⊆`. In this problem, `F` has two properties:

- **Monotone:** if `X ⊆ Y` then `F(X) ⊆ F(Y)`. Knowing more source vertices never causes previously inferred vertices to be lost.
- **Inflationary:** `X ⊆ F(X)`. Each round keeps old results and only adds new ones.

With finite `V`, the chain `R₀ ⊆ R₁ ⊆ R₂ ⊆ ...` cannot keep adding new vertices forever, so it stabilizes in finitely many rounds. Starting from `R₀=S` (or from `∅` and applying `F` to get `S`) yields the **least fixed point** containing `S`.

**Scope condition:** the argument above relies on a finite vertex set and a monotone/inflationary operator. On infinite domains, loops can grow forever without stopping, such as `0 → 1 → 2 → 3 → ...`. With non-monotone operators, execution can oscillate; never assume every feedback dataflow converges automatically.

### 4.3. Monotonicity and negation

In the "reachable vertices" query, **adding an edge** can only preserve or enlarge the reachable set. This is a monotone query over edge data under append-only updates.

Conversely, a condition like "select users who have **never** made a purchase" can lose results when a new purchase arrives. Negation, deletions, and certain aggregations are not monotone under the same set ordering. Incorporating them into fixed-point iteration requires defining data completeness points, stratification, state versioning, or corresponding update semantics.

### 4.4. Exact convergence vs. approximate convergence

For finite-set problems, the **exact** stopping criterion is no new elements. For floating-point problems like PageRank, iterative optimization, or equation solvers, we often use **approximate convergence**, e.g.:

\[
\lVert x_{k+1}-x_k\rVert < \varepsilon
\]

or checking the residual `||F(xₖ) − xₖ||`, depending on the algorithm. Explicitly state threshold `ε`, norm, iteration cap, numerical precision, and convergence conditions of the algorithm. **A tiny change between two rounds does not by itself guarantee a correct solution**; an algorithm can oscillate, converge very slowly, or stop at an unsatisfactory value.

## 5. Three ways to implement loops

### 5.1. Full recomputation (naive)

On each round, recompute `succ(Rₖ)` over the **entire** discovered set:

```text
R = {A}
repeat:
    candidate = R ∪ succ(R)
    if candidate == R:
        break
    R = candidate
```

This is easy to understand and prove correct, but already-known vertices are re-scanned on every round. When graphs are large and each round finds few new vertices, redundant work becomes significant.

### 5.2. Delta iteration (semi-naive)

Instead of expanding from all vertices in `Rₖ`, expand only from vertices **newly discovered in the previous round** `Δₖ` (*delta/frontier*):

\[
\begin{aligned}
R_0 &= S,\quad \Delta_0=S\\
\Delta_{k+1} &= \operatorname{succ}(\Delta_k)\setminus R_k\\
R_{k+1} &= R_k\cup\Delta_{k+1}
\end{aligned}
\]

When `Δ` is empty, no new vertices remain to propagate. Duplicates reached via multiple paths are removed by set difference.

```mermaid
flowchart LR
    S["Seeds"] --> R["State: R, frontier Δ"]
    E[("Edges")] --> X["Expand neighbors of Δ"]
    R --> X
    X --> N["New Δ = candidates minus R"]
    N --> U["Merge new Δ into R"]
    U --> Q{"New Δ empty?"}
    Q -- "No" --> R
    Q -- "Yes" --> O["Fixed point"]
```

Round trace for our example:

| `k` | `Δₖ` processed | `Rₖ` before expansion | `Δₖ₊₁` |
| ---: | --- | --- | --- |
| 0 | `{A}` | `{A}` | `{B, C}` |
| 1 | `{B, C}` | `{A, B, C}` | `{D, E}` |
| 2 | `{D, E}` | `{A, B, C, D, E}` | `{F}` |
| 3 | `{F}` | `{A, B, C, D, E, F}` | `∅` |

For **single-source** reachability with an appropriate adjacency list, each vertex enters the worklist at most once and its outgoing edges are scanned once; typical complexity is `O(|V| + |E|)` over the traversed subgraph. That is a property of graph traversal with a visited set, not a blanket performance guarantee for all fixed-point computations or distributed runtimes.

### 5.3. Worklists and asynchronous scheduling

A **worklist** holds work items not yet finished propagating. The scheduler can pull individual items and update state immediately, avoiding the need for all workers to wait at a barrier at the end of every round.

| Model | Progression style | Strengths | Problems to solve |
| --- | --- | --- | --- |
| **Bulk synchronous iteration** | Fix `Δₖ`, process, produce `Δₖ₊₁`, then advance round | Easy to understand and control round dependencies | Barrier overhead; slow workers stall the whole round |
| **Asynchronous worklist** | Newly ready items are processed immediately | Exploits emerging work, can cut waiting | State synchronization, deduplication, global convergence detection |
| **Delta iteration** | Focuses on new outputs instead of full recomputation | Cuts duplicate work on slowly changing data | Must store `R`, `Δ`, compute exact deltas, handle updates |

The **synchronous/asynchronous** and **full/delta** axes are independent choices: a delta algorithm can still run in supersteps, and an async worklist can still trigger redundant work without deduplication.

## 6. Incremental computation: inputs change after convergence

So far we have **converged on an input snapshot**. Another problem arises when source data changes: e.g., a running system adds new edges to the graph. We can recompute everything, or process only affected regions.

Distinguish two concepts often loosely called "incremental":

| Concept | Question | Example |
| --- | --- | --- |
| **Delta iteration within one computation** | What new work must the next round compute relative to the previous round? | Expand `Δ = {D, E}` to discover `F` |
| **Incremental maintenance across updates** | When **inputs change**, how should prior outputs update? | Adding edge `D → G` only expands `G` and vertices reachable from `G` |

Both techniques can be combined: after an input change generates a new delta, **propagate deltas until reaching a new fixed point**.

### 6.1. Adding edges: the relatively simple case

Suppose we already computed `R* = {A,B,C,D,E,F}`. We add two new edges:

```text
G → H
D → G
```

Because `D` is already reachable from `A`, `D → G` makes `G` reachable; from `G → H`, `H` follows. The new result is `{A,B,C,D,E,F,G,H}`. There is no need to re-scan paths from `A`, `B`, `C`, `E`, `F` because their known reachability has not changed.

If we add `B → C` where both `B` and `C` are already in `R*`, the reachability set **does not change**. The algorithm still records the new edge for potential future updates, yet does not re-emit the entire output just for an added edge.

### 6.2. Deleting edges and modifying data: positive deltas alone are not enough

In the original graph, `C → E` is the sole path to `E`, and `E → F` is the sole path to `F`. If **`C → E` is deleted**, both `E` and `F` must **disappear** from the set reachable from `A`. An algorithm that only unions new vertices (`R = R ∪ Δ`) produces wrong results because it **has no mechanism to retract** previously derived results.

Conversely, deleting `B → D` does not make `D` unreachable because `A → C → D` still exists. When retracting an item, you must check **remaining proof paths / supporting sources**, rather than blindly deleting every result that ever depended on it.

Common approaches include:

- **Recomputing** the whole graph or affected region upon deletions.
- Tracking **provenance**, reference/support counts, or dependency structures to know which outputs remain supported; cyclic derivations require extra care because self-supporting loops can create false support counts.
- Using **incremental view maintenance** engines capable of emitting negative/positive changes (*retractions*), updating state, and propagating to a new fixed point.
- Choosing an **append-only** data model when appropriate to simplify semantics, while still addressing duplicates and storage retention.

### 6.3. Aggregation deltas can also be negative

Suppose total revenue for `12/06` is `110`. Adding a valid `+30` transaction brings the total to `140`. Later amending a previously included transaction from `50` to `70` requires the incremental engine to express **retracting the old contribution `-50` and adding the new `+70`**, raising the total to `160`.

```text
Old total:           110
Add transaction:     +30   → 140
Edit 50 to 70:   -50, +70 → 160
```

For operators like `sum` or `count`, deltas combine fairly directly once keys, versions, and deletion semantics are defined. For `min/max`, `distinct`, many-to-many `join`, recursive derivations, or streaming windows, negative updates can demand richer state or provenance tracking.

## 7. Java 17 example: fixed point with worklist and edge additions

The program below illustrates both: **finding the reachable set for an initial snapshot**, then **incrementally expanding** when new edges arrive. Each newly reached vertex enters the queue once in its lifetime. `LinkedHashSet` deduplicates values and keeps display order easy to inspect.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

public class IncrementalReachability {
    private final Map<String, Set<String>> outgoing = new LinkedHashMap<>();
    private final Set<String> reached = new LinkedHashSet<>();
    private final Deque<String> worklist = new ArrayDeque<>();

    public void addSeed(String vertex) {
        if (reached.add(vertex)) {
            worklist.addLast(vertex);
        }
    }

    // Supports ADDING edges only. If the source is already reachable,
    // a newly reached target enters the worklist to propagate further.
    public void addEdge(String from, String to) {
        boolean isNewEdge = outgoing
            .computeIfAbsent(from, ignored -> new LinkedHashSet<>())
            .add(to);
        if (isNewEdge && reached.contains(from) && reached.add(to)) {
            worklist.addLast(to);
        }
    }

    public void converge() {
        while (!worklist.isEmpty()) {
            String vertex = worklist.removeFirst();
            for (String next : outgoing.getOrDefault(vertex, Set.of())) {
                if (reached.add(next)) {
                    worklist.addLast(next);
                }
            }
        }
    }

    public Set<String> result() {
        return new LinkedHashSet<>(reached);
    }

    public static void main(String[] args) {
        IncrementalReachability graph = new IncrementalReachability();
        graph.addEdge("A", "B");
        graph.addEdge("A", "C");
        graph.addEdge("B", "D");
        graph.addEdge("C", "D");
        graph.addEdge("C", "E");
        graph.addEdge("D", "B"); // Cycle B -> D -> B
        graph.addEdge("E", "F");

        graph.addSeed("A");
        graph.converge();
        System.out.println("Initial: " + graph.result());
        // Initial: [A, B, C, D, E, F]

        // Add two edges after reaching a stable result.
        graph.addEdge("G", "H");
        graph.addEdge("D", "G");
        graph.converge();
        System.out.println("After update: " + graph.result());
        // After update: [A, B, C, D, E, F, G, H]
    }
}
```

**Step-by-step trace:**

1. When adding initial edges, `reached` is empty so no vertices enter the worklist yet.
2. `addSeed("A")` enqueues `A`. `converge()` expands sequentially to `B`, `C`, `D`, `E`, `F`. When traversing `D → B`, `reached.add("B")` returns `false`, preventing an infinite loop.
3. After stabilizing, adding `G → H` causes no change because `G` is not reachable yet. Adding `D → G` discovers `G` and enqueues it. The next `converge()` processes `G → H`, adds `H`, and stops.
4. Adding an identical edge again does not grow the adjacency `Set`, so no duplicate work is triggered.

**Code limitations:** the program is single-threaded, accepts **only seed/edge additions**, and keeps all state in memory. It **does not support edge deletion, seed deletion, concurrent state updates, or crash recovery**. Running distributedly requires defining partitioning, durable state, fault replay, deduplication, backpressure, and global termination conditions; one cannot simply swap `Deque` for a network queue and assume semantics hold.

## 8. SQL example: recursive transitive closure query

A declarative way to express reachability is via a **recursive common table expression**. The following example targets PostgreSQL over an `edges` table of directed edges:

```sql
CREATE TABLE edges (
    src text NOT NULL,
    dst text NOT NULL
);

INSERT INTO edges (src, dst) VALUES
    ('A', 'B'), ('A', 'C'), ('B', 'D'), ('C', 'D'),
    ('C', 'E'), ('D', 'B'), ('E', 'F');

WITH RECURSIVE reachable(node) AS (
    SELECT 'A'::text
    UNION
    SELECT e.dst
    FROM edges AS e
    JOIN reachable AS r ON e.src = r.node
)
SELECT node FROM reachable ORDER BY node;
```

Query output:

```text
node
----
A
B
C
D
E
F
```

The non-recursive term seeds `A`. The recursive term finds neighbors of already-discovered nodes. `UNION` deduplicates `(node)` rows across iterations, allowing the query to terminate on a **finite** graph despite `B → D → B`. Replacing `UNION` with `UNION ALL` without cycle-prevention or another stopping condition could emit duplicate rows infinitely along cycles.

**Two important distinctions:**

- The CTE above computes reachability at **query execution time**. When `edges` changes, re-running the query **recomputes from current data**; SQL here does not automatically maintain incremental results across updates.
- How the engine executes recursion over intermediate working tables is an SQL implementation detail. Never equate `WITH RECURSIVE` with a single task runtime, thread, or message broker.

## 9. Loops in streaming and distributed systems

### 9.1. Closing feedback loops requires state and progress semantics

A design with feedback typically includes:

```mermaid
flowchart LR
    I["Input / changes"] --> P["Processing operator"]
    P --> N["Deduplicate, extract delta"]
    N --> C["State / checkpoint"]
    C --> Q{"New work left?"}
    Q -- "Yes" --> P
    Q -- "No" --> O["Consistent result"]
```

In streaming systems, a feedback loop cannot assume completion simply because no new records arrive at one instant: other records may be in flight over the network or sources may not have finished. Usually **epoch/iteration metadata, in-flight work tracking, source progress, and completion signals** are needed to know a loop has converged.

**Watermarks do not automatically mean fixed points.** Watermarks primarily reason about **event-time** progress in a stream model with time semantics. They do not prove that all recursive updates, in-flight messages, and pending effects have finished.

### 9.2. How do backpressure and duplicates interact?

If each update spawns multiple new updates, a feedback loop can amplify load. Suppose one vertex has tens of thousands of neighbors; without deduplication, the same vertex gets re-emitted along many paths, rapidly inflating worklists and queues. In streaming or distributed systems, you need:

- **Bound pending work** via demand/backpressure, quotas, or bounded queues per runtime.
- **Deduplicate by appropriate identity**, including vertex/result keys and computation session scope.
- **Partition state by key** to avoid two workers updating the same key without consistency rules.
- **Checkpoint and replay** needed state, ensuring replayed records do not duplicate business effects.
- **Measure progress**, such as new items per round, frontier size, processed count, latency, and in-flight messages.

In `CompletableFuture`, one **round** can be expressed with futures and the next round chained via new futures, yet there is no built-in feedback cycle or automatic global termination check. In Reactive Streams, `request(n)` throttles how many items downstream wants, without creating fixed-point convergence, deduplication, or crash-safe state persistence. Distributed iterative dataflow engines typically build these mechanisms at the runtime or application layer.

### 9.3. Retries and fixed-point correctness

When a task fails and retries, the same delta can be reprocessed. For **set-valued** results with `R = R ∪ Δ`, re-applying an old delta leaves the set unchanged thanks to union's idempotency. However, if each item triggers an external action like `INSERT`, sending an email, or charging an account, reprocessing can create duplicate side effects unless the sink is explicitly designed for it.

A fixed point of **logical state** and exactly-once **side effects** are two distinct requirements. A runtime with consistent checkpoints for operator state still needs transactions or idempotency keys to keep external writes aligned with business rules.

## 10. Costs and design pitfalls

| Symptom | Common cause | Analysis/fix |
| --- | --- | --- |
| Loop runs forever on cyclic graph | No `visited`/dedup state, or non-converging update rule | Define state key, merge operation, stopping rule, and feedback scope |
| Each round gets noticeably slower | Scanning full state instead of expanding deltas | Use worklists, semi-naive evaluation, or incremental maintenance |
| Premature termination in distributed system | One worker's queue is empty while messages are in flight | Global quiescence/termination detection, epoch and barrier management |
| Small data addition recomputes whole pipeline | Not retaining intermediate/dependency state | Maintain state and propagate deltas over affected parts |
| Data deleted yet old results persist | Algorithm only supports inserts and set union | Retractions/provenance or recomputing affected regions |
| Growing flood of duplicate tasks/messages | Many derivation paths yield the same result | Deduplicate before feedback, manage state and backpressure |
| Numerical iteration stops too early | Threshold `ε` not tied to required accuracy | Check residuals, error bounds, iteration limits, and math conditions |
| One partition becomes a bottleneck | Key skew or oversized fan-in join | Measure throughput, repartition, locally pre-combine where valid |

**Storage cost note:** maintaining full record-level dependencies to support exact deletions can consume substantial memory. Real systems trade off between storing lineage/provenance, storing only aggregated state, checkpointing, and selective recomputation. An algorithm optimal for append-only workloads is not necessarily good under frequent edits or deletions.

## 11. Choosing a model by requirements

| Problem | Usually suitable model | What to specify |
| --- | --- | --- |
| Finding all reachable vertices in a static graph | Fixed point via BFS/worklist or recursive query | Deduplication and data domain bounds |
| Transitive closure over multiple sources | Iterative relation computation, semi-naive evaluation | Source-target pair set can be huge; result IDs and joins |
| PageRank, score propagation, numerical optimization | Approximate numerical iteration | Update rules, convergence norm, damping/stability criteria |
| Graph continuously receiving added edges | Incremental reachability with positive deltas | Durable state and how new changes emit |
| Graph with edge additions, edits, and deletions | Incremental view maintenance with retractions or recomputation | Dependencies, provenance, version synchronization |
| Windowed stream aggregation | Stateful incremental aggregation | Event time, watermarks, late data, updates/retractions |
| Distributed multi-worker feedback | Runtime supporting iteration/progress or consistent worklist | Quiescence, checkpoints, dedup, backpressure, partitioning |

## 12. Practice exercises

**Exercise 1 — Reachability and fixed point.** For the graph in section 3, start from `A` and write out `R₀`, `Δ₀`, `Δ₁`, `Δ₂`, `Δ₃`, `Δ₄`. Explain why edge `D → B` does not cause an infinite loop. Identify the least fixed point.

**Exercise 2 — Incremental edge addition.** After converging, add `G → H` then `D → G`. State the first delta triggered after adding `D → G`, which new vertices are discovered, and why old edges do not need full reprocessing.

**Exercise 3 — Edge deletion and dependency proof.** Return to the original graph. If `C → E` is deleted, which vertices become unreachable? If `B → D` is deleted, is `D` still reachable? Why can a mechanism with only `R = R ∪ Δ` not handle both cases completely?

**Exercise 4 — Approximate fixed point.** Suppose a numerical iteration yields `x₀=0`, `x₁=1`, `x₂=0`, `x₃=1`, ... As steps increase, does the state converge? If using `|xₖ₊₁ − xₖ| < 0.01`, will the algorithm stop under this criterion? What should be done when a model does not guarantee convergence?

**Exercise 5 — Streaming and distribution.** One worker reports an empty worklist, while another worker is still sending deltas over the network. Can a fixed point be declared yet? Name at least three pieces of information/conditions to check before concluding. Distinguish the role of backpressure from termination detection.

### Reference answers

- **Exercise 1:** `R₀={A}`, `Δ₀={A}`, `Δ₁={B,C}`, `Δ₂={D,E}`, `Δ₃={F}`, `Δ₄=∅`; the least fixed point containing the seed is `{A,B,C,D,E,F}`. `B` was already recorded before examining `D → B`, so it is not re-added.
- **Exercise 2:** `G → H` alone does nothing because `G` is not yet reached; `D → G` triggers delta `{G}`, then `{H}`, then `∅`. Already-stabilized branches need no recomputation.
- **Exercise 3:** Deleting `C → E` removes `E` and `F`; deleting `B → D` still leaves path `A → C → D`. Deletions require retracting results that lose all supporting paths.
- **Exercise 4:** The oscillating sequence `0,1,0,1,...` does not converge; the absolute difference between consecutive steps is always `1`, so `0.01` is never satisfied. Verify algorithm convergence properties, add non-convergence detection or iteration caps, and report non-converged status.
- **Exercise 5:** Not yet; confirm no frontiers remain on any worker, no messages are in flight, current sources/rounds are complete per progress protocol, and state updates are consistent. Backpressure regulates load speed/pressure, whereas termination detection proves work has finished.

## 13. Key takeaways

- **Iteration** feeds new outputs back into a transformation to keep deriving results.
- **A fixed point** is a state unchanged by the transformation; for finite, monotone, inflationary set problems, iterating from seeds yields the least fixed point containing those seeds.
- **Delta/worklists** process only newly discovered items, cutting redundant scans during convergence.
- **Incremental computation across updates** preserves existing results and propagates input changes; deletions/edits require proper retraction semantics.
- **In distributed systems**, declaring convergence must account for in-flight work, state synchronization, deduplication, checkpoints, and backpressure.

When designing a dataflow with feedback loops, explicitly document **state, update operator, monotonicity, delta unit, and termination condition**. Those choices determine result correctness, processing cost, and operability as data evolves.
