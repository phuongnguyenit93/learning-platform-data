# Hopcroft–Karp Algorithm

**Hopcroft–Karp** is an algorithm for finding a **maximum matching** in a **bipartite graph**. The algorithm progressively increases the number of matched edges via **augmenting paths**, but does not search for an arbitrary path on each step: it uses **BFS** to build layers of **currently shortest augmenting paths**, then uses **DFS** to augment along a maximal set of paths of that length. Splitting execution into **BFS–DFS phases** achieves the classic **`O(E√V)`** complexity (plus initialization/isolated-vertex cost depending on implementation model), faster than finding one augmenting path at a time in O(VE) in many cases.

This lesson belongs to the **Matching and Assignment** topic. Application models include pairing students with eligible jobs, assigning workers to shifts, matching orders to resources, pairing machines to tasks, or problems asking to "pick the largest number of pairs such that each object is used at most once". **Important point:** Hopcroft–Karp **maximizes the number of pairs**, and does not optimize per-pair cost/weight. If each pairing has a distinct salary, distance, priority, or profit score, that is a **weighted matching/assignment** problem requiring a different algorithm.

This lesson progresses from matching definitions, distinguishing **maximal** vs. **maximum**, alternating and augmenting paths, Berge's lemma, BFS layering + DFS mechanics, correctness and complexity proofs, a **standalone Java 17+** implementation, extracting a **minimum vertex cover** via König's theorem, handling empty partitions/duplicate edges/isolated vertices, comparison with Kuhn and max flow, and cross-checking against brute force.

**Learning outcomes:** after this lesson you can implement Hopcroft–Karp for 0-based bipartite graphs, read `pairLeft/pairRight` matching arrays, explain why DFS follows only BFS layers, distinguish maximal from maximum matching, compute a minimum vertex cover from the final matching, and recognize practical limitations before applying it.

## 1. Bipartite Graphs and Matching Definition

A bipartite graph can be written:

**`G=(L∪R,E)`**, with **`L∩R=∅`**, and every edge connects a vertex on the **left side L** with a vertex on the **right side R**. No edge connects two vertices on the same side.

We index them separately:

- `L={0,1,...,n_L−1}`, corresponding to candidates/people/machines.
- `R={0,1,...,n_R−1}`, corresponding to jobs/shifts/resources.
- An edge `(u,v)` means left object u **is allowed** to pair with right object v.

In the code version, edges are stored **from left to right** for convenient adjacency list traversal. Conceptually the bipartite graph is **undirected**, not an arbitrary directed flow network: when searching for augmenting paths, we can move left-to-right on unmatched edges and backward on matched edges.

A **matching** `M⊆E` is a set of edges such that **no two edges share an endpoint**. Each left or right vertex appears in **at most one** matched pair.

**Matching size** is the number of chosen edges: **`|M|`**.

A matching is called **maximum** if `|M|` is largest among all matchings. Note: the objective is the number of pairs, not the total number of matched vertices (though that value equals `2|M|`).

### Maximal Differs from Maximum

- **Maximal matching:** no **single new edge can be added immediately** while keeping existing matched edges.
- **Maximum matching:** no other matching exists with **more edges**.

Every maximum matching is maximal, yet **maximal is not necessarily maximum**.

Example:

~~~text
Left                Right

L0 ---- R0
  \     
   \--- R1

L1 ---- R0
~~~

Edges: `(0,0),(0,1),(1,0)`.

The matching `M={(0,0)}` is **maximal**: no remaining edge has both endpoints unmatched. However, it is **not maximum**, because it can be replaced by `M'={(0,1),(1,0)}` with **2 pairs**.

A greedy program that visits each left vertex once and picks the first free right vertex only guarantees a valid matching; to achieve maximum, it needs the ability to **reroute old matched pairs** via augmenting paths.

### Perfect Matching and Left-Covering Matching

- **Left-perfect matching** occurs when every left vertex is matched; then `|M|=n_L`, requiring `n_R≥n_L`.
- A true **perfect matching** covers **every vertex on both sides**; requiring `n_L=n_R` and `|M|=n_L=n_R`.
- If the two sides have unequal vertex counts, a maximum matching can still be large without being perfect.

An **isolated** vertex (no incident edges) cannot participate in any matching. No algorithm can "invent a pairing" for it with another vertex.

## 2. Alternating Paths and Augmenting Paths

With respect to the current matching M:

- A **matched edge** is an edge in M.
- An **unmatched edge** is an edge in `E\M`.
- An **alternating path** is a path whose edges **alternate** matched/unmatched.
- An **augmenting path** is an alternating path starting at an **unmatched vertex** and ending at an **unmatched vertex on the opposite side**, with both first and last edges **unmatched**.

In a bipartite graph, an augmenting path starts at a free vertex in L and ends at a free vertex in R, so the number of edges on the augmenting path is **odd**: 1,3,5,...

### Flipping Edges Along an Augmenting Path

Suppose augmenting path P has k unmatched edges and k−1 matched edges. We **flip** edge states on P:

**`M' = M △ E(P)`**,

where `△` is the **symmetric difference**: edges in exactly one of the two sets remain in the result.

Consequences:

- Both endpoints of P, previously free, are now each matched once.
- Every internal vertex of P has exactly one matched edge in the path both before and after.
- Edges outside P do not change.
- Size increases by **exactly 1**: `|M'|=|M|+1`.

Hence if an augmenting path remains, M **cannot** be a maximum matching.

### Example Requiring Replacement of Old Pairs

Given three left vertices L0,L1,L2 and three right vertices R0,R1,R2, with edges:

- L0–R0, L0–R1.
- L1–R0.
- L2–R1, L2–R2.

Suppose the temporary matching is:

**`M={(L0,R0),(L2,R1)}`**, leaving L1 and R2 unmatched.

From L1, we find the augmenting path:

~~~text
L1 -- R0 == L0 -- R1 == L2 -- R2

-- : unmatched edge
== : matched edge
~~~

The path has 5 edges: unmatched, matched, unmatched, matched, unmatched.

Flipping edges gives:

**`M'={(L1,R0),(L0,R1),(L2,R2)}`**,

which has **3 pairs**. No step "assigns two right vertices to the same left vertex": old edges on the path are dropped right as new edges are added.

**Lesson:** a matching that cannot grow by **direct edge addition** can still grow through a chain of **pair swaps**.

## 3. Berge's Lemma: Exact Stopping Condition

**Berge's lemma:** a matching M is **maximum** if and only if **no augmenting path exists with respect to M**.

**Easy direction:** if an augmenting path exists, flipping edges increases `|M|` by 1 ⇒ M is not maximum.

**Converse direction:** suppose M is not maximum. Then a matching `M*` exists with `|M*|>|M|`. Consider the graph containing only edges appearing in **exactly one** of the two matchings: `M△M*`. Since each matching uses at most one edge at a vertex, every vertex in the symmetric-difference graph has degree at most 2. Its components are paths or cycles **alternating** between edges of M and M*.

The total number of edges in M* exceeds M, so at least one component must contain **more M* edges** than M edges. That component is an **alternating path starting/ending with an M* edge**, whose two endpoints are free with respect to M; it is an **augmenting path for M**.

Therefore if no augmenting path remains, M is already maximum.

This underpins correctness for many matching algorithms such as **Kuhn** and **Hopcroft–Karp**. The primary difference lies in **how augmenting paths are found and processed**, not in the final optimality theorem.

## 4. Why Does Hopcroft–Karp Process Augmenting Paths in Phases?

Simple approach: find any augmenting path via DFS, flip it, and search again. This is still correct, yet in the worst case can re-traverse many edges after each augmentation, giving an **O(VE)** bound for basic augmenting DFS.

Hopcroft–Karp improves on this with two combined operations:

1. **BFS:** determines the **shortest length** of remaining augmenting paths, while assigning **layers** to left vertices so DFS knows which transitions are valid.
2. **DFS:** within the constructed layers, finds as many **shortest** augmenting paths as possible in the same phase, flipping the matching when found and pruning dead-end branches.

After executing a maximal set of shortest augmenting paths in a phase, **the length of the shortest remaining augmenting path strictly increases**. Because we do not increment the matching one path at a time via a full graph traversal per path, the number of phases can be bounded by O(√V).

Each phase is **one BFS and multiple DFS calls**, not "one BFS before finding each individual augmenting path".

### Note on Shortest Paths

Shortest augmenting path here means **fewest edges**, not smallest weight, cost, or geometric distance. Graphs in this lesson are **unweighted**. If a problem requires a matching maximizing total profit, you cannot arbitrarily attach weights and expect plain Hopcroft–Karp to optimize total weight.

## 5. Representing a Matching with Two Arrays

With separate partitions:

- `pairLeft[u]` is the right vertex currently matched to left vertex u; **−1** if unmatched.
- `pairRight[v]` is the left vertex currently matched to right vertex v; **−1** if unmatched.

Invariant:

**`pairLeft[u]=v ⇔ pairRight[v]=u`.**

All entries start at −1, representing the empty matching.

When DFS finds an augmenting path and takes edge u–v at the end once v is unmatched or has been **freed** via recursive augmentation, update:

~~~text
pairLeft[u] = v
pairRight[v] = u
~~~

Recursive DFS calls unwind along the augmenting path and update the old pairs one by one. Every vertex remains matched at most once.

### Why Store Adjacency Only from the Left Side?

In the bipartite-specialized version, every augmenting path always goes:

**L → R along an edge**; if R is matched, it returns to the **L that is R's partner**.

Hence we only need:

- `adj[u]`: list of all right vertices v connected to u.
- `pairRight[v]`: to know which left vertex R v is matched with to continue.

No explicit residual network is required for these steps. Turning via `pairRight[v]` is precisely stepping backward along a **matched edge** in the alternating graph.

## 6. BFS Builds the Shortest Layers of Augmenting Paths

BFS starts **simultaneously from all free left vertices**:

- If `pairLeft[u]=−1`, set `dist[u]=0` and push u to the queue.
- If u is matched, set `dist[u]=INF` (unassigned layer in this phase).
- Set `shortest=INF`, representing the layer of the **virtual destination NIL** — any free right vertex.

When popping left vertex u from the queue, expand only if `dist[u]<shortest`. For each right vertex v in `adj[u]`:

- If `pairRight[v]=−1`, we found an augmenting path ending at a free R, at layer index **`dist[u]+1`**. Update `shortest=min(shortest,dist[u]+1)`.
- If v is matched to some left vertex x and `dist[x]=INF`, set `dist[x]=dist[u]+1` and enqueue x.

BFS succeeds when `shortest≠INF`. If no free right vertex is reachable by valid alternating steps, no augmenting path remains ⇒ the current matching is maximum.

### Why Is `dist` Stored Only for the Left Side?

Each time we move from left vertex u through a **matched** right vertex v back to its left partner x, we count that as one layer increment:

**`dist[x]=dist[u]+1`.**

Thus `dist[u]` counts the number of "transitions through a matched right vertex" from a free left to u, **not** the actual number of edges on the alternating path.

If u at layer d connects directly to a free right vertex, `shortest=d+1`. The corresponding actual augmenting path consists of **`2·shortest−1` edges**: each previous layer traverses one unmatched edge and one matched edge, followed by the final unmatched edge.

For example, augmenting path L1–R0–L0–R1–L2–R2 has 5 actual edges, while:

- `dist[L1]=0`.
- `dist[L0]=1`.
- `dist[L2]=2`.
- `shortest=3`.

The formula `2·3−1=5` matches.

### BFS Pseudocode

~~~text
bfs():
    queue = empty
    shortest = INF

    for each left vertex u:
        if pairLeft[u] == -1:
            dist[u] = 0
            queue.push(u)
        else:
            dist[u] = INF

    while queue not empty:
        u = queue.pop()
        if dist[u] >= shortest:
            continue

        for v in adj[u]:
            x = pairRight[v]
            if x == -1:
                shortest = min(shortest, dist[u] + 1)
            else if dist[x] == INF:
                dist[x] = dist[u] + 1
                queue.push(x)

    return shortest != INF
~~~

**Do not run BFS over all edges like a standard undirected path search ignoring match states.** The layer structure must reflect **alternating edges**: from L to an R not matched with L, then from a matched R back to **its exact partner**.

### Why Stop Expanding Layers Deeper Than `shortest`?

The goal of the phase is to find **currently shortest** augmenting paths. Once a free right destination is detected at layer `shortest`, continuing to expand left vertices with `dist≥shortest` cannot produce an augmenting path shorter than or equal to `shortest`. We can prune to save work.

BFS still needs to inspect all options at layers **strictly less than `shortest`** to record all shortest paths for DFS; do not terminate the entire BFS immediately upon finding **one** free target.

## 7. DFS Augments Along the Constructed Layers

Within the same phase, for each currently free left vertex u, call `dfs(u)`. DFS may follow only these rules:

- If edge u–v reaches an **unmatched** right vertex, accept ending the path only when **`dist[u]+1=shortest`**.
- If v is **matched** with x, recurse via `dfs(x)` only when **`dist[x]=dist[u]+1`**, i.e., from layer d to d+1.
- If all edges fail, set **`dist[u]=INF`** to mark u as a "dead end in this phase's subgraph" and avoid retrying the same state.

Pseudocode:

~~~text
dfs(u):
    for v in adj[u]:
        x = pairRight[v]

        if x == -1:
            if dist[u] + 1 == shortest:
                pairLeft[u] = v
                pairRight[v] = u
                return true

        else if dist[x] == dist[u] + 1 and dfs(x):
            pairLeft[u] = v
            pairRight[v] = u
            return true

    dist[u] = INF
    return false
~~~

When DFS returns true, unwinding steps update the matching. It does **not** merely "add an edge" but can swap multiple pairs along the augmenting path.

### One Complete Phase Loop

~~~text
matchingSize = 0

while bfs():
    for each left vertex u:
        if pairLeft[u] == -1:
            if dfs(u):
                matchingSize++

return matchingSize
~~~

Each successful `dfs(u)` flips one augmenting path, increasing cardinality by **exactly 1**. Multiple successes can occur in a single phase. When the next BFS returns false, no augmenting path remains and the result is maximum by Berge's lemma.

### Why Does DFS Never Infinite-Loop?

Whenever DFS traverses a matched right vertex to recurse on another left vertex, the mandatory condition is:

**`dist[nextLeft]=dist[currentLeft]+1`**.

The layer increases strictly across every call. Within a phase, the number of layers is finite, so DFS can never return to a left vertex already on the current call path. This is why no separate global `visited` array is needed just to prevent DFS cycles.

### Why Can `dist[u]=INF` Be Set Upon Failure?

If a shortest augmenting path cannot be completed from u through valid layer edges, no other DFS in **the same phase** needs to retry dead end u. Setting `INF` is a pruning step; it **does not** modify the matching. In the next phase, BFS recomputes `dist` completely, so pruning in the previous phase never loses any valid new augmenting path that appears later.

### Important Note on Stack Risk

Recursive DFS has depth equal to the number of left vertices on the candidate augmenting path, which can reach **O(V)** in special graphs. The Java 17 code below is an easy-to-read recursive implementation matching the standard algorithm; if inputs are very large and DFS depth could exceed stack limits, convert DFS to an **explicit stack** or configure stack appropriately after measurement. Do not conclude "since Hopcroft–Karp has O(√V) phases, a DFS call is only O(√V) deep" — those are two different quantities.

## 8. Full Two-Phase Example: Long Augmenting Path After First Pass

Given edges in order:

~~~text
L0: R0, R1
L1: R0
L2: R1, R2
~~~

Initially the matching is empty. The first BFS sets `dist=0` for L0, L1, L2. Since direct edges connect free left vertices to free R vertices, `shortest=1`.

During phase 1 DFS in left order:

- L0 matches R0.
- L1 tries R0, which is matched to L0; L0 is at `dist=0`, not layer `dist[L1]+1=1`, so it does not recurse; L1 stays unmatched.
- L2 matches R1.

Matching after phase 1:

**`M={(L0,R0),(L2,R1)}`**, size 2.

Phase 2 BFS:

1. L1 is the only free left vertex, `dist[L1]=0`.
2. L1→R0, R0 matched L0 ⇒ `dist[L0]=1`.
3. L0→R1, R1 matched L2 ⇒ `dist[L2]=2`.
4. L2→R2, R2 free ⇒ `shortest=3`, augmenting path has 5 actual edges.

Phase 2 DFS flips:

~~~text
L1 -- R0 == L0 -- R1 == L2 -- R2
~~~

New matching:

**`M={(L0,R1),(L1,R0),(L2,R2)}`**, size 3.

Phase 3 BFS has no free left vertices and returns false immediately. Result:

- `matchingSize=3`.
- `pairLeft=[1,0,2]`.
- `phases=2` (counting only phases where BFS returned true).

This example illustrates that **finding direct edges from free left to free right is not enough**. Longer alternating paths are needed to complete the matching.

## 9. Why Are Multiple Augmenting Paths Per Phase Faster?

Within one phase, all discovered augmenting paths have the **shortest length**. DFS modifies the matching to take a maximal set of vertex-disjoint augmenting paths within the layer graph. Once no more shortest paths can be augmented in the current layer structure, the phase ends. The next BFS finds that the shortest remaining augmenting path is strictly longer.

Core of the theoretical analysis:

1. **Each phase takes O(V+E)** for BFS plus DFS work across edges/layers (with proper dead-end pruning).
2. **Shortest augmenting path length strictly increases after each phase**; call this length ℓ.
3. Up to a threshold around `√V`, the number of phases while ℓ is small is **O(√V)** because ℓ increases as an integer.
4. Once all remaining augmenting paths are longer than `√V`, the remaining number of augmentations to reach an optimal matching is also only **O(√V)**.

Reason for step 4: consider the symmetric difference between current matching M and optimal matching M*. The components increasing cardinality are **vertex-disjoint** augmenting paths. Each remaining augmenting path longer than √V occupies **Ω(√V)** distinct vertices, so with V total vertices there can be at most **O(√V)** such paths. The number of augmentations needed equals `|M*|−|M|`, which is bounded accordingly.

Combining the two stages gives **O(√V) phases**, each O(E) on the edge-bearing part plus vertex initialization cost, yielding the familiar bound:

**`O(E√V)`** with `V=|L|+|R|` in the standard model, or **`O((V+E)√V)`** as a conservative bound making per-phase scanning of isolated vertices explicit.

**O(V+E) memory:** adjacency lists, `pairLeft/pairRight` arrays, `dist`, and the BFS queue. Output/cover arrays also take O(V).

### Why Is It Not O(VE) in Every Case?

An algorithm finding one augmenting path at a time may need O(V) searches of O(E) each; Hopcroft–Karp batches shortest paths in **lots**. Still, this does not mean every dataset runs faster: very small or sparse graphs can make simple Kuhn code practically competitive.

### Java Version Without a Separate DFS Edge Pointer

The illustrative code uses standard DFS with `dist[u]=INF` upon failure. Pruning dead-end layer branches yields O(E) total DFS work per phase under standard Hopcroft–Karp analysis. Another variant keeps a "current arc"/iterator per left vertex to avoid re-scanning edges within a phase; when used, flipped matchings and pointer resets at phase start must be handled correctly. Adding that structure is unnecessary to explain the core idea.

## 10. Complete Java 17+: Matching, Pairs, and Vertex Cover

The program below takes `nLeft,nRight≥0` and an edge list `(left,right)`. Both sides are **0-indexed separately**. To avoid confusion, even if L0 and R0 share index 0, they are **two distinct vertices**.

**Data contract:**

- Allows **duplicate edges** (listing the same `(left,right)` pair multiple times). They do not allow a vertex to match twice; maximum matching size by vertex pairs is unchanged.
- Allows **isolated vertices**, an empty side, or empty E altogether.
- Rejects negative or out-of-bounds indices exceeding `nLeft/nRight`; `nLeft,nRight` non-negative; null edges rejected.
- Supports only **bipartite graphs with a known bipartition**. If input is a general undirected graph, run two-coloring first to verify bipartiteness and extract the partition.
- If the graph is **non-bipartite**, this algorithm does not replace the Blossom algorithm for general maximum matching.
- No edge weights; does not solve minimum-cost matching.

Results returned by `solve`:

- `size`: number of pairs in the maximum matching.
- `pairs`: strings `"L-index–R-index"` in ascending left order, displaying a concrete matching.
- `coverL` and `coverR`: minimum vertex cover of the bipartite graph, explained in the next section.
- `phases`: number of phases where BFS succeeded and DFS ran (excluding the final BFS returning false).

Save as **`HopcroftKarpDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class HopcroftKarpDemo {
    private static final int INF = Integer.MAX_VALUE;

    private record Edge(int left, int right) {}

    private record Result(
            int size,
            List<String> pairs,
            List<Integer> coverL,
            List<Integer> coverR,
            int phases) {}

    private static final class Solver {
        private final int nLeft;
        private final int nRight;
        private final List<Integer>[] adj;
        private final int[] pairLeft;
        private final int[] pairRight;
        private final int[] dist;
        private int shortest;
        private int phases;

        @SuppressWarnings("unchecked")
        Solver(int nLeft, int nRight) {
            if (nLeft < 0 || nRight < 0) {
                throw new IllegalArgumentException(
                        "Partition sizes must be nonnegative");
            }
            this.nLeft = nLeft;
            this.nRight = nRight;
            adj = (List<Integer>[]) new List[nLeft];
            for (int u = 0; u < nLeft; u++) {
                adj[u] = new ArrayList<>();
            }
            pairLeft = new int[nLeft];
            pairRight = new int[nRight];
            dist = new int[nLeft];
            Arrays.fill(pairLeft, -1);
            Arrays.fill(pairRight, -1);
        }

        void addEdge(int u, int v) {
            if (u < 0 || u >= nLeft
                    || v < 0 || v >= nRight) {
                throw new IllegalArgumentException(
                        "Bipartite edge out of range");
            }
            // Duplicate pairs are harmless for cardinality.
            adj[u].add(v);
        }

        private boolean bfs() {
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            shortest = INF;

            for (int u = 0; u < nLeft; u++) {
                if (pairLeft[u] == -1) {
                    dist[u] = 0;
                    queue.addLast(u);
                } else {
                    dist[u] = INF;
                }
            }

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                if (dist[u] >= shortest) {
                    continue;
                }

                for (int v : adj[u]) {
                    int matchedLeft = pairRight[v];
                    if (matchedLeft == -1) {
                        // The virtual NIL endpoint is reached.
                        shortest = Math.min(
                                shortest, dist[u] + 1);
                    } else if (dist[matchedLeft] == INF) {
                        dist[matchedLeft] = dist[u] + 1;
                        queue.addLast(matchedLeft);
                    }
                }
            }
            return shortest != INF;
        }

        private boolean dfs(int u) {
            for (int v : adj[u]) {
                int matchedLeft = pairRight[v];

                if (matchedLeft == -1) {
                    if (dist[u] + 1 == shortest) {
                        pairLeft[u] = v;
                        pairRight[v] = u;
                        return true;
                    }
                } else if (dist[matchedLeft] == dist[u] + 1
                        && dfs(matchedLeft)) {
                    pairLeft[u] = v;
                    pairRight[v] = u;
                    return true;
                }
            }

            dist[u] = INF; // Prune failed layer states.
            return false;
        }

        // By Konig's theorem, a min vertex cover can be built
        // from alternating reachability after max matching.
        private Result buildResult(int size) {
            boolean[] seenLeft = new boolean[nLeft];
            boolean[] seenRight = new boolean[nRight];
            ArrayDeque<Integer> queue = new ArrayDeque<>();

            for (int u = 0; u < nLeft; u++) {
                if (pairLeft[u] == -1) {
                    seenLeft[u] = true;
                    queue.addLast(u);
                }
            }

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();

                for (int v : adj[u]) {
                    // L -> R only along an UNMATCHED edge.
                    if (pairLeft[u] == v) {
                        continue;
                    }
                    if (!seenRight[v]) {
                        seenRight[v] = true;
                        int matchedLeft = pairRight[v];
                        // R -> L only along the MATCHED edge.
                        if (matchedLeft != -1
                                && !seenLeft[matchedLeft]) {
                            seenLeft[matchedLeft] = true;
                            queue.addLast(matchedLeft);
                        }
                    }
                }
            }

            List<String> pairs = new ArrayList<>();
            List<Integer> coverL = new ArrayList<>();
            List<Integer> coverR = new ArrayList<>();

            for (int u = 0; u < nLeft; u++) {
                if (pairLeft[u] != -1) {
                    pairs.add(u + "-" + pairLeft[u]);
                }
                if (!seenLeft[u]) {
                    coverL.add(u);
                }
            }
            for (int v = 0; v < nRight; v++) {
                if (seenRight[v]) {
                    coverR.add(v);
                }
            }

            if (coverL.size() + coverR.size() != size) {
                throw new IllegalStateException(
                        "Konig certificate mismatch");
            }

            return new Result(
                    size, List.copyOf(pairs),
                    List.copyOf(coverL),
                    List.copyOf(coverR), phases);
        }

        Result run() {
            int size = 0;
            phases = 0;

            while (bfs()) {
                phases++;
                for (int u = 0; u < nLeft; u++) {
                    if (pairLeft[u] == -1 && dfs(u)) {
                        size++;
                    }
                }
            }
            return buildResult(size);
        }
    }

    static Result solve(
            int nLeft, int nRight, Edge... edges) {
        if (edges == null) {
            throw new IllegalArgumentException(
                    "Edge list must not be null");
        }
        Solver solver = new Solver(nLeft, nRight);
        for (Edge e : edges) {
            if (e == null) {
                throw new IllegalArgumentException(
                        "Null bipartite edge");
            }
            solver.addEdge(e.left(), e.right());
        }
        return solver.run();
    }

    private static void show(
            String name, int nLeft, int nRight, Edge... edges) {
        Result result = solve(nLeft, nRight, edges);
        System.out.println(
                name + ": size=" + result.size()
                + ", pairs=" + result.pairs()
                + ", coverL=" + result.coverL()
                + ", coverR=" + result.coverR()
                + ", phases=" + result.phases());
    }

    public static void main(String[] args) {
        show("Reroute", 3, 3,
                new Edge(0, 0), new Edge(0, 1),
                new Edge(1, 0), new Edge(2, 1),
                new Edge(2, 2));

        show("Partial", 4, 3,
                new Edge(0, 0), new Edge(1, 0),
                new Edge(2, 1), new Edge(3, 1));

        show("Mixed cover", 4, 4,
                new Edge(0, 0), new Edge(1, 1),
                new Edge(2, 1), new Edge(3, 2),
                new Edge(3, 3));

        show("No edges", 3, 2);

        show("Duplicates", 2, 2,
                new Edge(0, 0), new Edge(0, 0),
                new Edge(1, 0), new Edge(1, 1));

        show("Empty left", 0, 3);
        show("Empty right", 3, 0);

        show("Alternating", 3, 3,
                new Edge(0, 0), new Edge(1, 0),
                new Edge(1, 1), new Edge(2, 1));

        show("Complete", 3, 3,
                new Edge(0, 0), new Edge(0, 1),
                new Edge(0, 2), new Edge(1, 0),
                new Edge(1, 1), new Edge(1, 2),
                new Edge(2, 0), new Edge(2, 1),
                new Edge(2, 2));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac HopcroftKarpDemo.java
java HopcroftKarpDemo
~~~

**Exact stdout** given the edge order in the code:

~~~text
Reroute: size=3, pairs=[0-1, 1-0, 2-2], coverL=[0, 1, 2], coverR=[], phases=2
Partial: size=2, pairs=[0-0, 2-1], coverL=[], coverR=[0, 1], phases=1
Mixed cover: size=3, pairs=[0-0, 1-1, 3-2], coverL=[0, 3], coverR=[1], phases=1
No edges: size=0, pairs=[], coverL=[], coverR=[], phases=0
Duplicates: size=2, pairs=[0-0, 1-1], coverL=[0, 1], coverR=[], phases=1
Empty left: size=0, pairs=[], coverL=[], coverR=[], phases=0
Empty right: size=0, pairs=[], coverL=[], coverR=[], phases=0
Alternating: size=2, pairs=[0-0, 1-1], coverL=[], coverR=[0, 1], phases=1
Complete: size=3, pairs=[0-0, 1-1, 2-2], coverL=[0, 1, 2], coverR=[], phases=1
~~~

### Why Is Stdout One Specific Matching, Not Every Matching?

A maximum matching need not be **unique**. The code iterates u in ascending order, and each adjacency list preserves input edge order. Hence it produces **a** reproducible maximum matching for the concrete example. Reordering edges can change the chosen pairs and phase count, while **maximum size** and **minimum vertex cover size** stay unchanged.

**Partial example:** 4 left vertices but only two useful right vertices R0, R1; maximum matching has only 2 pairs, with several ways to assign L0 or L1 to R0, and L2 or L3 to R1. The code picks `{L0–R0,L2–R1}`.

**Mixed cover example:** three pairs matched, and one minimum vertex cover is `{L0,L3,R1}`, containing vertices on **both sides**, rather than all left or all right.

**No edges/Empty partitions examples:** no feasible pairs exist, yielding an empty matching, empty cover, `phases=0`.

**Duplicates example:** the same pair `(0,0)` is listed twice; it **does not allow matching L0 with R0 twice**. The code still matches each vertex at most once.

## 11. Minimum Vertex Cover from a Matching

A **vertex cover** is a vertex set C such that **every edge of the graph** has at least one endpoint in C. We want to cover with the **fewest vertices**.

**König's theorem** on bipartite graphs:

**`maximumMatchingSize = minimumVertexCoverSize`.**

This is a characteristic theorem of bipartite graphs; it does not apply verbatim to arbitrary graphs. We can use the Hopcroft–Karp result to **extract a minimum vertex cover**, which is both useful for the companion problem and serves as an **independent optimality certificate** for the pair count.

### Constructing the Vertex Cover via Alternating Paths

After finding a maximum matching:

1. Push **all unmatched left vertices** into a queue and mark `Z_L`.
2. From a visited left vertex u, traverse **unmatched edges** u–v to mark right vertices v in `Z_R`.
3. From a visited right vertex v, if v is matched with left vertex x, traverse **that matched edge** v–x and mark x in `Z_L`.
4. Repeat until no new vertices are found.

Then a minimum vertex cover is:

**`C=(L\Z_L) ∪ Z_R`.**

In Java, `seenLeft=Z_L`, `seenRight=Z_R`. Therefore:

- `coverL` consists of **unvisited** left vertices.
- `coverR` consists of **visited** right vertices.

### Why Does the Formula Cover Every Edge?

Consider edge `(u,v)`:

- If u is not in Z_L, then u is in `L\Z_L`, so the edge is covered from the left side.
- If u is in Z_L, any **unmatched** edge from u leads to v in Z_R. If edge `(u,v)` is **matched**, u is a matched left vertex and could only be visited through v itself, so v is also in Z_R (no free left vertex has a matched edge). Thus the edge is covered from the right side.

Every edge is covered.

### Why Is the Cover Minimum?

Every matched edge requires an endpoint in any vertex cover, and matched edges share no vertices; thus **every cover has at least |M| vertices**.

The alternating-reachability construction picks **exactly one endpoint of each matched edge** and **no extra vertices**: every visited right vertex is matched (if a free right vertex were reachable, an augmenting path would exist, contradicting maximum matching). Hence the cover vertex count equals **|M|**.

The formula meets the lower bound ⇒ the cover is **minimum**. The check:

**`coverL.size()+coverR.size()==matchingSize`**

is a useful internal sanity check, though **insufficient without verifying that every edge is covered**. The independent test suite below checks both.

### Mixed Cover Example

Edges:

`(0,0),(1,1),(2,1),(3,2),(3,3)`.

Matching from code: `{(0,0),(1,1),(3,2)}`, leaving L2 free.

Alternating traversal from L2:

- L2→R1 via an unmatched edge.
- R1→L1 via a matched edge.
- From L1 there are no other unmatched edges.

Thus:

`Z_L={L2,L1}`, `Z_R={R1}`.

Cover result:

**`(L\Z_L)∪Z_R={L0,L3,R1}`**.

These three vertices cover every edge and match the matching size 3. This also illustrates why a minimum cover need not lie entirely on the left or entirely on the right.

## 12. Connection to Hall's Theorem and Matching Everyone

**Hall's theorem:** in a bipartite graph `(L,R,E)`, a matching **covering all vertices of L** exists if and only if for **every subset S⊆L**:

**`|N(S)|≥|S|`**,

where `N(S)` is the set of right vertices adjacent to at least one vertex in S.

Intuition: any group S of people must have at least |S| **distinct** available jobs so two people are not forced onto the same job.

A model failing Hall:

~~~text
L0 -- R0
L1 -- R0
L2 -- R1
L3 -- R1
~~~

Choose `S={L0,L1}`, `N(S)={R0}`, so `|N(S)|=1<2=|S|`. It is impossible to match both L0 and L1, let alone all four left vertices. Hopcroft–Karp returns `size=2`.

### Relationship with Alternating Reachability

If free left vertices remain after a maximum matching, the set Z_L of left vertices reachable via alternating paths from those free left vertices typically supplies a **Hall witness**:

- Because the matching is maximum, no **free** right vertex is reachable from the free left vertices.
- Every right vertex in Z_R is matched to a left vertex in Z_L.
- At least one free left vertex belongs to Z_L.
- Hence **`|Z_L|>|Z_R|=|N(Z_L)|`**.

The set Z_L violates Hall's condition. This explains why pair count **cannot** increase further: a left group is "competing for" too few right vertices.

**Note:** if the goal is to match all vertices in L, simply check `matchingSize==nLeft` after Hopcroft–Karp; there is no need to enumerate all `2^{nLeft}` subsets S to check Hall's theorem manually.

## 13. Limitations and Variants to Distinguish

### 13.1. Maximum-Cardinality vs. Minimum-Cost Matching

Hopcroft–Karp optimizes **number of pairs**. If you need:

- Most pairs possible, and then minimum total cost.
- 1–1 matching with an n×n cost matrix.
- Maximizing total compatibility score of chosen pairs.

then a model with **weights/costs** is required. Appropriate approaches can be the **Hungarian algorithm** for assignment, or **min-cost max-flow** in an appropriate network, each with its own assumptions and complexity.

You cannot run Hopcroft–Karp and assume the first matching found has minimum cost across all maximum matchings. Edge traversal order selects **one** matching without guaranteeing weight values.

### 13.2. Many-to-One Matching

If each person takes only one task, yet each task has a **quota** of multiple people, that is **b-matching/capacitated assignment**. It can be reduced to max flow using edges of capacity `quota` or solved via specialized algorithms. `pairRight[v]` stores only **one** left vertex and cannot be used as-is for `quota>1`.

### 13.3. Non-Bipartite Graphs

If the input is an arbitrary undirected graph containing an **odd cycle**, all vertices cannot be partitioned into two sides with every edge crossing between them. General maximum matching algorithms must handle **odd blossoms** and harder alternating cycles, such as **Edmonds' blossom algorithm**. Hopcroft–Karp applies only when a bipartition is **already given or verified**.

If the input is an edge list without an L/R partition, BFS two-coloring can detect bipartiteness and build `nLeft`/`nRight` before using the code here. Never feed a same-side edge into a left–right API by arbitrarily relabeling vertices.

### 13.4. Reducing Matching to Max Flow

Build a directed network:

- Super-source s connects to each left vertex L with capacity 1.
- Each valid edge L–R becomes an arc L→R with capacity 1.
- Each right vertex R connects to super-sink t with capacity 1.

A unit integer flow along a path s→L→R→t corresponds to one matched pair. The integrality theorem for integer capacities guarantees an integer optimal flow exists, so:

**`maximumFlowValue=maximumBipartiteMatchingSize`**.

This is a general proof/modeling technique, whereas for unweighted bipartite matching, Hopcroft–Karp exploits the bipartite structure to achieve the specialized `O(E√V)` bound.

### 13.5. Kuhn / DFS Augmenting Paths

Kuhn's algorithm iterates over left vertices, using DFS each time to find an augmenting path (potentially swapping the partner of a right vertex). It is simple and often suitable for small graphs or one small side. The classic bound of the basic implementation is **O(VE)**.

Hopcroft–Karp still uses augmenting paths, but batches them by **shortest length**, instead of calling an independent DFS for each left vertex with a fresh search each time. Hence it needs the `dist` array and phase loop.

### 13.6. Not Required to Print a Unique Matching

For the complete graph `K_{3,3}`, there are **3! = 6** different perfect matchings by vertex pairing. The code prints one matching `{0–0,1–1,2–2}` due to edge order, yet other permutations are also maximum.

If a problem asks to **count maximum matchings** or **determine whether a matching is unique**, plain Hopcroft–Karp does not answer those two questions. In particular, counting perfect matchings in general bipartite graphs is significantly harder than just finding maximum cardinality.

## 14. Practical Time Bounds and Java Implementation Details

### Memory Analysis

Arrays:

- `adj[u]` for left u: total list length equals E (including duplicate edges).
- `pairLeft`: `nLeft` elements.
- `pairRight`: `nRight` elements.
- `dist`: `nLeft` elements.
- BFS `queue`: at most O(nLeft) vertices.
- `seenLeft/seenRight` and alternating queue for min cover: O(V).
- DFS call stack: at most O(V) in the worst case.

Total **O(V+E)**.

### No Need to Store Augmenting Paths as a List

Backtracking DFS updates `pairLeft/pairRight` right as it proves an augmenting path can complete. Thus the code needs no `List<Edge>` per path. When DFS succeeds from a `matchedLeft` at a deeper layer, the caller simply assigns its chosen u–v pair to complete the flip.

### Avoid Arbitrary Use of `visited`

Many simple Kuhn implementations keep a `visited[]` array marking left vertices tried **within a single DFS**, then reset it for the next DFS. In Hopcroft–Karp, `dist[]` encodes layers, and pruning failed states with `dist[u]=INF` suffices for the standard version. Adding a `visited` array with the wrong lifetime (e.g., persisting across phases) can miss valid augmenting paths.

### BFS Depth Differs from Augmenting Path Edge Count

The code stores `dist` for **left vertices** and `shortest` as the termination layer. Do not print `shortest` and call it "the number of edges in the augmenting path" without converting via `2·shortest−1`.

### Duplicate Edges

Suppose the input contains `(0,0)` twice. L0's adjacency list has two entries for R0. When L0 matches with R0, both represent the same **matched vertex pair**. The code does not create two capacity units or allow a right vertex to match twice; the matching remains a set of pairs with distinct endpoints.

Duplicate edges only enlarge adjacency lists and may slow the algorithm down. If the input has many duplicates, **`(left,right)` pairs** can be deduplicated beforehand to save time and memory, provided the problem treats duplicates as a single compatibility option.

### E=0 or Empty Partition Cases

With no edges, BFS visits free left vertices but reaches no free right vertex via edges, returning false. Matching `size=0`, empty cover. If `nLeft=0`, there are no left vertices and BFS returns false immediately; if `nRight=0`, there are no valid edges and it also returns 0.

This is why stating the full complexity **O(V+E)** for initialization and scans is preferable to literally reading `O(E√V)=0` when E=0.

## 15. Independent Testing via Brute-Force Matching and Vertex Cover

To be confident the code is correct, do not just re-run the same Hopcroft–Karp with a different edge order and compare results. You can use a **fundamentally different oracle** on small graphs.

### 15.1. Brute-Forcing All Matchings

For `nLeft,nRight≤6` or `7`, use backtracking over each left vertex:

- Take the next unprocessed left u.
- First branch: **leave u unmatched**.
- For each right v adjacent to u and **still unused**, try matching u→v and recurse to the next u.
- Release v on backtrack.
- The largest matching size across branches is the oracle result.

This approach uses neither BFS layering nor the "augmenting path" idea. It is an exponential/factorial combinatorial search suitable for small test suites, yet independent enough to catch bugs.

If the input has duplicate edges `(u,v)`, the oracle should treat them as **one endpoint-pair option**, not multiply ways because of duplicate input lines; maximum cardinality does not change.

### 15.2. Brute-Forcing Vertex Cover

For small total V, enumerate subsets of chosen left and right vertices and verify **every edge** has at least one chosen endpoint. Find the smallest vertex count.

By König's theorem, we must have:

**`bruteMaximumMatchingSize = bruteMinimumCoverSize = HopcroftKarpSize`**.

This cross-checks three witnesses:

1. A valid matching with `size` pairs.
2. A cover genuinely covering **every edge**, with `size` vertices.
3. Brute force confirming no larger matching and no smaller cover exists.

### 15.3. Edge Cases to Include

| Scenario | Guaranteed Outcome |
|---|---|
| One partition empty | Matching 0, cover empty |
| No edges | Matching 0, cover empty |
| Single edge | Matching 1 |
| Many left connected to one right | At most 1 pair via that right |
| Many right connected to one left | At most 1 pair via that left |
| Duplicate edge `(u,v)` | Does not increase pair count |
| Isolated vertex | That vertex cannot match |
| Complete graph `K_{a,b}` | Maximum matching has `min(a,b)` pairs |
| Initial greedy matching gets stuck | Alternating augmenting path fixes it |
| Augmenting paths of length 5,7,... edges | Layered DFS must find when needed |
| Multiple maximum matchings | Size invariant, specific pairs may vary |
| No left-perfect matching | `size<nLeft`; Hall obstruction exists |
| Left-perfect matching exists | `size=nLeft` |
| Final matching | Every edge covered by a min cover of size equal to matching |
| Out-of-bounds edge index | Throws `IllegalArgumentException` |
| Non-bipartite input graph | API must not be used as if validly partitioned |

### 15.4. Controlled Random Generation

For each trial:

1. Pick `nLeft,nRight` from `0..6`.
2. Randomly generate up to 20 valid `(u,v)` pairs; allow duplicates.
3. Run Hopcroft–Karp.
4. Compute brute matching via backtracking over left vertices and used right set.
5. Compute brute minimum vertex cover by subset enumeration.
6. Verify `matchingSize==bruteMatching==bruteCover==|coverL|+|coverR|`.
7. Verify printed pairs have valid endpoints, actually exist in input, and repeat no left/right vertex.
8. Verify every input edge has u in `coverL` **or** v in `coverR`.
9. Permute input order: size and min-cover size must remain unchanged; specific matching may change.

In particular, test graphs where the **first phase yields a non-maximum matching**: e.g., Reroute in section 8 requires **two BFS–DFS phases**, rather than just grabbing initial direct edges.

## 16. Common Pitfalls When Implementing Hopcroft–Karp

1. **Confusing maximal with maximum:** inability to add a direct edge does not mean optimal cardinality is reached.
2. **Merging left/right indices into one range without mapping:** L0 and R0 are two distinct vertices.
3. **Confusing a matching with a vertex cover:** a matching picks vertex-disjoint edges, a cover picks vertices touching every edge.
4. **Assigning the same R to two L vertices:** `pairLeft` and `pairRight` must be updated consistently.
5. **Using only greedy DFS without reassigning old pairs:** misses augmenting paths and returns too small a size.
6. **Running BFS on plain edges without stepping matched-right → matched-left:** layers fail to reflect alternating paths.
7. **Starting BFS from all left vertices, including matched ones:** corrupts layers and may allow paths not starting free.
8. **Stopping the entire BFS at the first free right vertex seen:** misses other shortest-path choices in the phase.
9. **Allowing DFS to terminate at a free R at length different from `shortest`:** breaks the shortest-path blocking mechanism.
10. **Allowing DFS to recurse to `matchedLeft` without checking `dist[next]=dist[u]+1`:** can cycle and breaks the complexity proof.
11. **Forgetting to set `dist[u]=INF` when DFS fails:** repeats dead-end states within the same phase.
12. **Leaving `dist[u]=INF` from an old phase without resetting:** the next BFS must rebuild layers from the new matching.
13. **Forgetting to increment `matchingSize` once when DFS from a free left succeeds:** reported pair count will be wrong.
14. **Flipping one edge on an augmenting path while forgetting downstream edges:** breaks `pairLeft/pairRight` invariant.
15. **Counting the final failed BFS as a phase:** if reporting successful phases, increment only after `bfs()` returns true.
16. **Thinking `dist` is the actual edge count of the augmenting path:** `dist` counts steps across matched L–R pairs, using its own formula.
17. **Keeping `visited[]` across phases without resetting:** skips newly appearing augmenting paths.
18. **Assuming the printed matching is unique:** multiple maximum matchings are normal.
19. **Taking vertex cover as `ZL∪ZR`:** the correct formula is `(L\ZL)∪ZR`.
20. **Starting cover BFS from matched left vertices instead of free left vertices:** fails to yield a valid König certificate.
21. **Traversing L→R along matched edges when building cover without proof:** the standard alternating formula needs unmatched L→R and matched R→L.
22. **Forgetting that a free right reachable from an unmatched left means an augmenting path remains:** the matching is not yet maximum.
23. **Solving a weighted problem as if only cardinality mattered:** the algorithm does not optimize total cost.
24. **Applying to non-bipartite graphs:** general matching must handle odd cycles/blossoms.
25. **Confusing many-to-one quota with 1–1 matching:** `pairRight` stores only one partner.
26. **Claiming `O(E√V)` means 0 steps when E=0:** array initialization and vertex scans still run.
27. **Assuming DFS depth is O(√V):** O(√V) phases does not limit the length of a single augmenting path.
28. **Letting duplicate edges double-count matching size:** duplicate endpoints do not create an extra usable vertex.
29. **Checking only matching size without checking pairs and cover:** code might count right yet update pairs wrong.
30. **Not testing augmenting paths longer than 1:** easily misses the core logic of Hopcroft–Karp.

## 17. Self-Check Questions

**Question 1.** In `K_{5,3}`, how many edges can a maximum matching have?  
**Answer:** 3, because each right vertex participates in at most one pair and the right side has only 3 vertices. Three distinct left vertices can be chosen to match with the three right vertices.

**Question 2.** No single edge can be added to a matching; is it maximum yet?  
**Answer:** Not necessarily. It is only guaranteed to be **maximal**. You must check for augmenting paths.

**Question 3.** In a 7-edge augmenting path, how many edges are matched before flipping and by how much does the matching increase after flipping?  
**Answer:** 3 matched edges and 4 unmatched edges; flipping increases the matching by **1**.

**Question 4.** Why does BFS increment `dist[left]` by one when stepping through a matched right vertex?  
**Answer:** Because that is one alternating transition `L→R→L` (two actual edges). The free-right layer ends the augmenting path and is encoded as `shortest=dist[u]+1`.

**Question 5.** Why does `cover=(L\Z_L)∪Z_R` have size equal to the maximum matching?  
**Answer:** Every matching edge has exactly one endpoint chosen, and every right vertex in Z_R is matched when the matching is maximum, so the cover picks exactly one endpoint per matched edge. Any cover must contain at least one endpoint per matched edge; since matching edges are disjoint, the lower bound is |M| and the constructed cover achieves that exact bound.

**Question 6.** Can changing the edge input order change the result?  
**Answer:** It can change the **specific pairs** and number of phases, but cannot change **maximum cardinality**. Minimum vertex cover size also equals that cardinality.

## 18. Pre-Submission Checklist

- Confirmed input is **bipartite** and L/R index mapping is right?
- Is the goal **most pairs**, rather than optimizing weights or quotas?
- Are `pairLeft/pairRight` always symmetric and initialized to −1?
- Does BFS start from **all free left vertices** with `dist=0`, and matched left vertices with `dist=INF`?
- Upon meeting a matched right vertex, does it step to **the exact `matchedLeft`** to form the next layer?
- Upon meeting a free right vertex, does it update **`shortest`** instead of stopping BFS too early?
- Does DFS only move along `dist[nextLeft]=dist[u]+1`?
- Does DFS terminate at a free right vertex only when `dist[u]+1=shortest`?
- Does failed DFS prune with `dist[u]=INF`, and does the next phase's BFS reset layers?
- Does matching size increment only when DFS from a free left succeeds, by 1 each time?
- When the final BFS returns false, is it verified no augmenting path remains per Berge?
- Is complexity computed by number of **phases** rather than multiplying one BFS per individual augmenting path?
- If outputting cover, were Z_L, Z_R found by alternating BFS from **unmatched left vertices**?
- Were `coverL=L\Z_L` and `coverR=Z_R` taken, and verified to cover every edge?
- Was `|cover|=|matching|` checked per König?
- Tested empty partition, no edges, duplicate edges, isolated vertices, `K_{a,b}`, and long augmenting paths?
- Checked size against brute-force matching and cover on small graphs?
- For large graphs, is recursive DFS depth stack-safe or should it become iterative?
- If perfect/left-perfect matching is required, is size compared against `nLeft/nRight` per definition?
- If cost/quota/general matching is needed, was another appropriate model chosen?

**Conclusion:** Hopcroft–Karp solves **maximum-cardinality matching in bipartite graphs** by repeating phases: **BFS builds layers of shortest augmenting paths**, then **DFS flips multiple augmenting paths on valid layers**. When no augmenting path remains, the matching is maximum by Berge's lemma; the property that shortest augmenting path length increases after every phase yields the standard **`O(E√V)`** bound. From the maximum matching, a **minimum vertex cover** can be built by finding vertices reachable via alternating paths from free left vertices and applying **`(L\Z_L)∪Z_R`**, both solving another important problem and providing an optimality certificate via König's theorem.
