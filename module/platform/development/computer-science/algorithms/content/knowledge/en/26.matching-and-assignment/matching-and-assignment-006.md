# Minimum Vertex Cover in Bipartite Graphs from Matching

> **Topic:** Computer Science Algorithms → **Matching and Assignment**.  
> **Goal:** Find a **minimum vertex cover** (MVC) of an **undirected bipartite graph** after computing a **maximum bipartite matching**. Understand **Kőnig's theorem**, the **alternating-path** traversal starting from unmatched left vertices, the formula `(L\Z_L)∪(R∩Z_R)`, optimality proof, Java 17 implementation, brute-force verification, and avoiding confusion with the general-graph problem.

## 1. The Problem and Output Interpretation

Given a bipartite graph `G=(L∪R,E)`:

- `L` is the **left** vertex set, typically 0-indexed `0..nL−1`.
- `R` is the **right** vertex set, **separately** 0-indexed `0..nR−1`.
- Every edge connects a vertex in L with a vertex in R. There is no edge between two vertices on the same side.
- The graph here is **undirected**. In code, `adj[u]` contains the indices v in R connected to left vertex u.

A **vertex cover** is a set of vertices `C⊆L∪R` such that **every edge `(u,v)∈E` has at least one endpoint in C**. Both endpoints need not be chosen; one endpoint suffices to "cover" the edge.

A **minimum vertex cover** is a vertex cover with the **fewest vertices** among all valid vertex covers:

`minimize |C| subject to: ∀(u,v)∈E, u∈C or v∈C`.

If the graph has no edges, **C=∅**, size 0, is the optimal solution.

### 1.1. What Is a Matching?

A **matching** M is a set of edges such that **no two edges share a vertex**.

- Each vertex matches with **at most one vertex on the opposite side**.
- A **free/unmatched** vertex is one not incident to any edge in M.
- A **maximum-cardinality matching** (*maximum matching*) has the **largest number of edges**, denoted `ν(G)=|M*|`.
- A **maximal matching** (*maximal by inclusion*) is merely a matching to which no edge can be added while preserving the matching property. It is **not necessarily** a maximum-cardinality matching.

Distinguishing **maximum** and **maximal** is crucial, because the formula below for recovering an optimal vertex cover **requires a maximum matching**.

### 1.2. Matching Differs from Vertex Cover

A matching **picks edges** such that no edges share an endpoint. A vertex cover **picks vertices** such that every edge has a chosen endpoint. They are sets of different kinds of objects, yet on bipartite graphs **their optimal values are equal**.

For a single edge `L0—R0`: the maximum matching chooses that edge, size 1; a minimum vertex cover can choose `{L0}` or `{R0}`, size 1.

### 1.3. What Should the Output Return?

A complete program should return:

1. `matchingSize`: number of edges in the maximum matching.
2. `pairLeft[u]`: the R vertex matched with u, or `-1` if u is free.
3. `pairRight[v]`: the L vertex matched with v, or `-1` if v is free.
4. `Z_L`, `Z_R`: vertices reached via alternating paths starting from **all free vertices in L**.
5. `coverLeft = L\Z_L` and `coverRight = Z_R`.
6. `coverSize = |coverLeft|+|coverRight| = matchingSize`.

Returning two separate lists `coverLeft` and `coverRight` prevents confusing `L0` with `R0`, which share the same integer index yet are **two distinct vertices**.

## 2. Kőnig's Theorem: Bridge Between Matching and Vertex Cover

**Kőnig's theorem:** for every **finite bipartite** graph,

`|maximum matching| = |minimum vertex cover|`.

Commonly denoted:

`ν(G) = τ(G)`,

where ν is the maximum matching size and τ is the minimum vertex cover size.

This equality **does not hold for all undirected graphs**. For example, a three-vertex triangle is **non-bipartite**: maximum matching has size 1, yet every vertex cover requires at least 2 vertices.

### 2.1. Easy Inequality: Every Vertex Cover ≥ Every Matching

Take **any matching M**, consisting of k vertex-disjoint edges. To cover those k edges, we must select **at least k vertices**, because a single vertex cannot cover **two edges of M** (they share no endpoint).

Hence for every cover C:

`|M| ≤ |C|`.

In particular:

`ν(G) ≤ τ(G)`.

This step holds on **every graph**, with no bipartiteness assumption needed.

### 2.2. Hard Step: From a Maximum Matching, Build a Cover of Equal Size

On bipartite graphs, we use alternating paths from unmatched left vertices to construct C satisfying:

`|C| = |M|`.

Combining with the inequality above:

`|M| ≤ τ(G) ≤ |C| = |M|`.

Thus C is a **minimum vertex cover**, and simultaneously M is a **maximum matching**. Sections 4–5 present the algorithm and step-by-step proof.

## 3. Alternating Paths and Augmenting Paths

Given the current matching M.

An **alternating path** is a path in the graph whose edges alternate:

`not in M, in M, not in M, in M, ...`.

Starting from an **unmatched vertex in L**, we traverse:

1. From **L to R** via an **edge not in M**.
2. From **R to L** via an **edge currently in M** (if that R is matched).
3. Repeat until no further edges can be traversed.

An **augmenting path** is an alternating path starting and ending at **two free vertices** (one in L, one in R). Flipping membership in M along every edge of an augmenting path **increases matching size by 1**.

### 3.1. Example Requiring Re-Augmenting an Old Matching

```text
L0 -- R0
 | 
 R1

L1 -- R0
```

Two left vertices L0,L1; two right vertices R0,R1; edges `(L0,R0)`, `(L0,R1)`, `(L1,R0)`.

Suppose the temporary matching is only `M={(L0,R0)}`, leaving L1 unmatched:

- From L1 take unmatched edge `(L1,R0)`.
- R0 is matched to L0, so follow matched edge `(R0,L0)`.
- From L0 take unmatched edge `(L0,R1)`.
- R1 is unmatched ⇒ an **augmenting path** is found.

Flipping edges along this path gives the new matching:

`M'={(L1,R0),(L0,R1)}`, size 2.

Stopping at matching size 1 and trying to apply Kőnig's theorem to report MVC size 1 would be wrong. **A maximum matching must be found first.**

### 3.2. Criterion for a Maximum Matching

**Berge's lemma:** a matching M has maximum size if and only if **no augmenting path exists** relative to M.

On bipartite graphs, an augmenting path starts at a free vertex in L and ends at a free vertex in R. Hopcroft–Karp or augmenting DFS (*Kuhn*) exploits this criterion to find a maximum matching.

Once the matching is maximum, alternating traversal from free vertices in L **cannot** reach any free vertex in R. This is a key condition in proving `|cover|=|matching|`.

## 4. Algorithm to Recover Vertex Cover from Maximum Matching

Suppose we already have a maximum matching M, stored as:

- `pairL[u] = v` if `(L_u,R_v)∈M`, else `-1`.
- `pairR[v] = u` if `(L_u,R_v)∈M`, else `-1`.

### 4.1. Step 1 — Select All BFS Sources

Initialize `Z_L=∅`, `Z_R=∅`.

**Enqueue all unmatched L vertices**, i.e., `pairL[u]==-1`, and mark them in `Z_L`.

Do not pick just one unmatched vertex: distinct connected components and alternating branches can originate from multiple source vertices.

### 4.2. Step 2 — Traverse Alternating Paths

Loop while the queue contains a left vertex u:

- For each edge `(u,v)` from L to R **not in M** (`pairL[u]!=v`):
  - If `R_v` is not yet in `Z_R`, add v.
  - If `R_v` is matched with `L_x` (`pairR[v]=x`), and x is not yet in `Z_L`, add x and enqueue x.
  - If `R_v` is **unmatched**, an augmenting path is found ⇒ the initial matching **was not maximum**, and the MVC must not be claimed optimal.

We only need to queue vertices on the **L side**; upon reaching R via an unmatched edge, immediately step back along its matched edge to L if one exists. Equivalently, one can search the state graph with two vertex types and alternating edges.

### 4.3. Step 3 — Build the Vertex Cover

After the queue empties, set:

`C = (L \ Z_L) ∪ (R ∩ Z_R)`.

Since `Z_R⊆R`, the concise form is:

`coverLeft = {u∈L : u∉Z_L}`,

`coverRight = {v∈R : v∈Z_R}`.

**Rule of thumb:**

- On **L**, pick vertices **NOT reached**.
- On **R**, pick vertices **REACHED**.

Do not take `(L∩Z_L)∪(R\Z_R)`; that is the opposite selection, which is generally not a vertex cover.

### 4.4. Pseudocode

```text
minimumVertexCoverAfterMaximumMatching(adj, pairL, pairR):
    ZL[0..nL-1] = false
    ZR[0..nR-1] = false
    queue = empty

    for u in L:
        if pairL[u] == -1:
            ZL[u] = true
            queue.push(u)

    while queue not empty:
        u = queue.pop()
        for v in adj[u]:
            if pairL[u] == v:
                continue                  // Do not go L->R along matched edge.
            if ZR[v]:
                continue
            ZR[v] = true

            x = pairR[v]
            if x == -1:
                error("Matching was not maximum")
            if not ZL[x]:
                ZL[x] = true
                queue.push(x)              // R->L along matched edge.

    coverLeft  = all u such that not ZL[u]
    coverRight = all v such that ZR[v]

    assert size(coverLeft) + size(coverRight) == |M|
    assert for every edge (u,v):
        u in coverLeft OR v in coverRight

    return coverLeft, coverRight
```

### 4.5. Cost of the Recovery Phase Alone

Each left vertex enters the queue at most once, and each left adjacency edge is scanned at most once. Hence:

- Time: `O(|L|+|R|+|E|)`.
- Auxiliary space: `O(|L|+|R|)` for visited flags, queue, and output lists (excluding input).

If a maximum matching is already available, **no additional optimization algorithm is needed**: just one pass over the alternating edge network.

## 5. Proof That the Recovered Vertex Cover Is Valid

Let `Z_L, Z_R` be the two sets reached after BFS, and:

`C=(L\Z_L)∪Z_R`.

Consider **any edge** `(u,v)∈E`.

### 5.1. If u Is Not in Z_L

When `u∉Z_L`, u itself lies in `L\Z_L`, so `u∈C`. The edge is covered.

### 5.2. If u Is in Z_L and the Edge Is Not in M

The algorithm inspects **unmatched** edges from every `u∈Z_L`, so v is added to `Z_R`. Since `v∈Z_R⊆C`, the edge is covered.

### 5.3. If u Is in Z_L and the Edge Is in M

Vertex u is **matched**, so it cannot be a free BFS root. Therefore u could only be added to `Z_L` by traversing **from `R_v` (matched with u)** along matched edge `(v,u)`. Hence `v∈Z_R⊆C`.

Thus every edge in E has at least one endpoint in C: **C is a valid vertex cover**.

### 5.4. Why Does C Have No "Extra" Vertices Relative to the Matching?

Because M is maximum, BFS encounters no free R; doing so would yield an augmenting path, a contradiction. Hence **every `v∈Z_R` is matched**.

On the other hand, **all unmatched L vertices are in `Z_L` from the start**, so the left vertices selected into `L\Z_L` are also **matched**.

For each matched edge `(u,v)∈M`:

- If `u∈Z_L`, then `v∈Z_R`: **v** is chosen, u is not.
- If `u∉Z_L`, then `v∉Z_R`: because if v had been visited, the backward matched edge v→u would have placed u into `Z_L`. Thus **u** is chosen, v is not.

**Each matched edge contributes exactly one vertex to C**, with no overlap since matching edges share no endpoints. Moreover, every chosen vertex belongs to a matched edge.

It follows that:

`|C| = |M|`.

Since `|M|` is a lower bound for every cover (section 2.1), C is both a **valid** cover and meets the lower bound, so **C is minimum**.

### 5.5. Kőnig's Theorem Proved

From `|M|≤τ(G)` and the constructed cover `|C|=|M|`, it follows that:

`τ(G)=ν(G)`.

This is an **algorithmic proof**: not only do we know the two quantities are equal, we also obtain an **optimal vertex list**.

## 6. Running Example: Vertex Cover Containing Both L and R Vertices

Consider a graph with 7 left vertices `L0..L6` and 6 right vertices `R0..R5`. Adjacency list:

| Left vertex | Adjacent right vertices |
|---|---|
| L0 | R0, R1 |
| L1 | R0 |
| L2 | R1 |
| L3 | R2 |
| L4 | R2, R3 |
| L5 | R3, R4 |
| L6 | *(none)* |

R5 is also an isolated vertex (no edges). Input has **8 edges in total**.

### 6.1. A Maximum Matching

We can choose pairs:

```text
L0 - R0
L2 - R1
L3 - R2
L4 - R3
L5 - R4
```

Number of matched edges = **5**. L1 and L6 are unmatched; R5 is also unmatched.

This is a maximum matching because there are only **5 R vertices with edges**, so no matching can have more than 5 edges. Furthermore, the vertex cover below has size 5, forming a dual optimality certificate.

### 6.2. Initializing the Alternating Search

Unmatched L vertices:

`L1`, `L6`.

Start:

`Z_L={L1,L6}`, `Z_R=∅`.

L6 is isolated and expands no further. L1 has unmatched edge L1—R0, adding R0 to `Z_R`. R0 is matched to L0, so follow the backward matched edge to L0, adding L0 to `Z_L`.

Continue from L0: edge L0—R1 is **not in the matching**, so add R1 to `Z_R`. R1 is matched to L2, so add L2 to `Z_L`. L2 only has the matched edge to R1, with no unmatched edges to expand further.

Result:

`Z_L={L0,L1,L2,L6}`.

`Z_R={R0,R1}`.

### 6.3. Building the Min Vertex Cover

By the formula:

`coverLeft=L\Z_L={L3,L4,L5}`.

`coverRight=Z_R={R0,R1}`.

Thus:

`C={L3,L4,L5,R0,R1}` and `|C|=5`.

Checking every edge:

- L0—R0 and L0—R1 are covered by R0 or R1.
- L1—R0 is covered by R0.
- L2—R1 is covered by R1.
- L3—R2 is covered by L3.
- L4—R2 and L4—R3 are covered by L4.
- L5—R3 and L5—R4 are covered by L5.

No uncovered edge remains. Since the maximum matching also has 5 vertex-disjoint edges, no cover can have size <5. Conclusion: **C is a minimum vertex cover**.

### 6.4. Matchings and Vertex Covers Need Not Be Unique

We can swap the pairing of the first three vertices to:

`(L1,R0), (L0,R1)`

leaving L2 unmatched; the matching still has size 5, so maximum matching is **not unique**.

Minimum vertex covers need not be unique either. On the graph above, there are **4 distinct minimum vertex covers** (each of size 5):

```text
1. Left=[3, 4, 5], Right=[0, 1]
2. Left=[4, 5],    Right=[0, 1, 2]
3. Left=[5],       Right=[0, 1, 2, 3]
4. Left=[],        Right=[0, 1, 2, 3, 4]
```

The alternating-path algorithm returns **one** optimal cover; it does not promise to list all optimal covers.

### 6.5. How Are Isolated Vertices Handled?

L6 is isolated and unmatched, so it **belongs to `Z_L`** and is **not** placed in `coverLeft`.

R5 is isolated, unreachable from unmatched L, so it **does not belong to `Z_R`** and is not placed in `coverRight`.

This matches intuition: an isolated vertex covers no edges, so there is no reason to include it in a **minimum vertex cover** when every vertex has unit positive cost.

## 7. Java 17 Implementation — Hopcroft–Karp + Minimum Vertex Cover

**Hopcroft–Karp** finds a maximum matching in a bipartite graph by:

1. Layered BFS from all unmatched L vertices, determining the shortest length of augmenting paths.
2. DFS finding **multiple shortest augmenting paths** in one phase and updating the matching.
3. Repeating until no augmenting path remains.

Then it runs **another alternating-path BFS** to recover C via Kőnig's theorem.

### 7.1. Standalone Program

Save as **`BipartiteMinVertexCoverHopcroftKarpDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class BipartiteMinVertexCoverHopcroftKarpDemo {
    record Result(int matchingSize, int phases,
                  int[] pairLeft, int[] pairRight,
                  List<Integer> zLeft, List<Integer> zRight,
                  List<Integer> coverLeft, List<Integer> coverRight) {
        int coverSize() {
            return coverLeft.size() + coverRight.size();
        }
    }

    static final class Solver {
        final int nLeft, nRight;
        final int[][] adj;
        final int[] pairL, pairR, dist;

        Solver(int nLeft, int nRight, int[][] adj) {
            if (nLeft < 0 || nRight < 0 || adj.length != nLeft) {
                throw new IllegalArgumentException("Invalid sizes");
            }
            this.nLeft = nLeft;
            this.nRight = nRight;
            this.adj = adj;
            for (int[] row : adj) {
                for (int v : row) {
                    if (v < 0 || v >= nRight) {
                        throw new IllegalArgumentException("Bad right index");
                    }
                }
            }
            pairL = new int[nLeft];
            pairR = new int[nRight];
            dist = new int[nLeft];
            Arrays.fill(pairL, -1);
            Arrays.fill(pairR, -1);
        }

        // Shortest distance from a free L to a free R
        // measured by L-to-R steps in an augmenting path.
        int bfsLayer() {
            Arrays.fill(dist, -1);
            ArrayDeque<Integer> q = new ArrayDeque<>();
            for (int u = 0; u < nLeft; u++) {
                if (pairL[u] == -1) {
                    dist[u] = 0;
                    q.addLast(u);
                }
            }

            int shortest = Integer.MAX_VALUE;
            while (!q.isEmpty()) {
                int u = q.removeFirst();
                if (dist[u] >= shortest) {
                    continue;
                }

                for (int v : adj[u]) {
                    int mate = pairR[v];
                    if (mate == -1) {
                        shortest = Math.min(shortest, dist[u] + 1);
                    } else if (dist[mate] == -1) {
                        dist[mate] = dist[u] + 1;
                        q.addLast(mate);
                    }
                }
            }
            return shortest;
        }

        boolean dfsAugment(int u, int shortest) {
            for (int v : adj[u]) {
                int mate = pairR[v];
                boolean usable;

                if (mate == -1) {
                    usable = dist[u] + 1 == shortest;
                } else {
                    usable = dist[mate] == dist[u] + 1
                            && dfsAugment(mate, shortest);
                }

                if (usable) {
                    pairL[u] = v;
                    pairR[v] = u;
                    return true;
                }
            }

            dist[u] = -1; // No shortest augmenting path left from u.
            return false;
        }

        Result solve() {
            int matchingSize = 0;
            int phases = 0;

            while (true) {
                int shortest = bfsLayer();
                if (shortest == Integer.MAX_VALUE) {
                    break;
                }

                phases++;
                for (int u = 0; u < nLeft; u++) {
                    if (pairL[u] == -1 && dfsAugment(u, shortest)) {
                        matchingSize++;
                    }
                }
            }

            // Traverse alternating reachability from ALL unmatched L.
            boolean[] zL = new boolean[nLeft];
            boolean[] zR = new boolean[nRight];
            ArrayDeque<Integer> q = new ArrayDeque<>();

            for (int u = 0; u < nLeft; u++) {
                if (pairL[u] == -1) {
                    zL[u] = true;
                    q.addLast(u);
                }
            }

            while (!q.isEmpty()) {
                int u = q.removeFirst();

                for (int v : adj[u]) {
                    if (pairL[u] == v || zR[v]) {
                        continue; // Traverse L->R only on unmatched edges.
                    }

                    zR[v] = true;
                    int mate = pairR[v];

                    if (mate == -1) {
                        throw new IllegalStateException(
                                "Reachable free R: not maximum");
                    }
                    if (!zL[mate]) {
                        zL[mate] = true;
                        q.addLast(mate);
                    }
                }
            }

            List<Integer> reachedL = new ArrayList<>();
            List<Integer> reachedR = new ArrayList<>();
            List<Integer> coverL = new ArrayList<>();
            List<Integer> coverR = new ArrayList<>();

            for (int u = 0; u < nLeft; u++) {
                if (zL[u]) reachedL.add(u);
                else coverL.add(u);
            }
            for (int v = 0; v < nRight; v++) {
                if (zR[v]) {
                    reachedR.add(v);
                    coverR.add(v);
                }
            }

            if (coverL.size() + coverR.size() != matchingSize) {
                throw new IllegalStateException("Kőnig equality failed");
            }
            for (int u = 0; u < nLeft; u++) {
                for (int v : adj[u]) {
                    if (!coverL.contains(u) && !coverR.contains(v)) {
                        throw new IllegalStateException("Uncovered edge");
                    }
                }
            }

            return new Result(matchingSize, phases,
                    pairL.clone(), pairR.clone(),
                    List.copyOf(reachedL), List.copyOf(reachedR),
                    List.copyOf(coverL), List.copyOf(coverR));
        }
    }

    public static void main(String[] args) {
        int[][] graph = {
            {0, 1}, {0}, {1}, {2}, {2, 3}, {3, 4}, {}
        };
        Result r = new Solver(7, 6, graph).solve();

        System.out.println("Max matching size: " + r.matchingSize());
        System.out.println("Pair left: "
                + Arrays.toString(r.pairLeft()));
        System.out.println("Pair right: "
                + Arrays.toString(r.pairRight()));
        System.out.println("HK BFS phases: " + r.phases());
        System.out.println("Z_L: " + r.zLeft());
        System.out.println("Z_R: " + r.zRight());
        System.out.println("Min cover left: " + r.coverLeft());
        System.out.println("Min cover right: " + r.coverRight());
        System.out.println("Min cover size: " + r.coverSize());

        Result perfect = new Solver(
                2, 2, new int[][]{{0, 1}, {0}}).solve();
        System.out.println("Perfect-left matching: "
                + perfect.matchingSize() + ", cover size: "
                + perfect.coverSize() + ", phases: "
                + perfect.phases());

        Result empty = new Solver(
                2, 3, new int[][]{{}, {}}).solve();
        System.out.println("No-edge matching: "
                + empty.matchingSize() + ", cover size: "
                + empty.coverSize());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 BipartiteMinVertexCoverHopcroftKarpDemo.java
java BipartiteMinVertexCoverHopcroftKarpDemo
```

Stdout:

```text
Max matching size: 5
Pair left: [0, -1, 1, 2, 3, 4, -1]
Pair right: [0, 2, 3, 4, 5, -1]
HK BFS phases: 1
Z_L: [0, 1, 2, 6]
Z_R: [0, 1]
Min cover left: [3, 4, 5]
Min cover right: [0, 1]
Min cover size: 5
Perfect-left matching: 2, cover size: 2, phases: 2
No-edge matching: 0, cover size: 0
```

### 7.2. Why Does Hopcroft–Karp Layered BFS Differ from Cover-Recovery BFS?

**Layered BFS** in `bfsLayer` runs **while maximizing the matching** and finds the shortest length of remaining **augmenting paths**. `dfsAugment` updates the matching by following matching layers.

**Cover-recovery BFS** runs only **after no augmenting path remains**. It explores all vertices reachable from free L vertices via alternating edges, without looking for free R destinations since under maximality no free R is reachable.

The two BFS passes serve different goals; do not reuse the `dist` array from the maximization phase to deduce `Z_L/Z_R` without proving it records exact reachability.

### 7.3. Why Must `pairL` and `pairR` Be Symmetric?

If `pairL[u]=v`, then `pairR[v]` must equal u, and vice versa. When DFS re-pairs a branch, update **both** arrays correspondingly. Never update only one direction: the cover-building algorithm needs to know who is matched to v in order to follow the R→L edge.

### 7.4. Why Is `shortest` Necessary?

If BFS only checked "some augmenting path exists somewhere" and DFS wandered freely along arbitrary paths, the code could still find a matching yet lose Hopcroft–Karp's phased layering property. `shortest` restricts DFS paths to **shortest augmenting length**, giving the algorithm its characteristic complexity.

### 7.5. Checking the Returned Results

The code self-verifies:

1. `|coverLeft|+|coverRight| == matchingSize`.
2. Every input edge has one endpoint in the corresponding cover.
3. No free R is reachable from free L in alternating BFS.

Thus if either phase has a bug, the program does not silently print a "plausible-looking" wrong list.

### 7.6. Hopcroft–Karp Complexity

Let `V=nL+nR`, `E=|E|`.

- Hopcroft–Karp: `O(E sqrt(V))` under standard analysis (plus `O(V+E)` initialization).
- Reconstruction BFS: `O(V+E)`.
- Total: `O(V+E sqrt(V))` for `V≥1, E≥1`.
- Space: `O(V+E)` for adjacency, pairing arrays, levels, queue, reachability, and outputs.

In the sample code, the final check uses `List.contains` on cover lists, which can make the **extra validation step** slower than `O(V+E)` on large inputs. In production, check via `boolean[] inCoverL/inCoverR` to keep validation `O(V+E)` too, or omit validation outside performance loops. This **does not** change the core complexity of Hopcroft–Karp.

## 8. Java 17 Implementation — Simple Kuhn DFS for Comparison

For moderate-sized inputs, **Kuhn's** algorithm using DFS to find augmenting paths from each L vertex is easy to write:

1. Initially all R are unmatched.
2. For each `L_u`, run DFS through adjacent R vertices using a **fresh `seenRight`** array per search.
3. If `R_v` is free, match `u-v`. If `R_v` is already matched to `L_x`, try **pushing x to another R** recursively.
4. On success, update `pairR[v]=u`.
5. After scanning all L, build `pairL` from `pairR`.

Kuhn still finds a **maximum matching**, though typically slower than Hopcroft–Karp on large graphs.

### 8.1. Standalone Program

Save as **`KuhnMatchingVertexCoverDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class KuhnMatchingVertexCoverDemo {
    record Result(int matchingSize, int[] pairLeft,
                  List<Integer> zLeft, List<Integer> zRight,
                  List<Integer> coverLeft, List<Integer> coverRight) {}

    static boolean augment(int u, int[][] adj,
                           int[] pairRight, boolean[] seenRight) {
        for (int v : adj[u]) {
            if (seenRight[v]) continue;
            seenRight[v] = true;

            if (pairRight[v] == -1
                    || augment(pairRight[v], adj, pairRight, seenRight)) {
                pairRight[v] = u;
                return true;
            }
        }
        return false;
    }

    static Result solve(int nLeft, int nRight, int[][] adj) {
        if (nLeft < 0 || nRight < 0 || adj.length != nLeft) {
            throw new IllegalArgumentException("Invalid sizes");
        }
        for (int[] row : adj) {
            for (int v : row) {
                if (v < 0 || v >= nRight) {
                    throw new IllegalArgumentException("Bad right ID");
                }
            }
        }

        int[] pairRight = new int[nRight];
        Arrays.fill(pairRight, -1);
        int size = 0;

        for (int u = 0; u < nLeft; u++) {
            if (augment(u, adj, pairRight, new boolean[nRight])) {
                size++;
            }
        }

        int[] pairLeft = new int[nLeft];
        Arrays.fill(pairLeft, -1);
        for (int v = 0; v < nRight; v++) {
            if (pairRight[v] != -1) {
                pairLeft[pairRight[v]] = v;
            }
        }

        boolean[] zL = new boolean[nLeft];
        boolean[] zR = new boolean[nRight];
        ArrayDeque<Integer> queue = new ArrayDeque<>();

        for (int u = 0; u < nLeft; u++) {
            if (pairLeft[u] == -1) {
                zL[u] = true;
                queue.addLast(u);
            }
        }

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : adj[u]) {
                if (pairLeft[u] == v || zR[v]) continue;

                zR[v] = true;
                int mate = pairRight[v];
                if (mate == -1) {
                    throw new IllegalStateException(
                            "A free right vertex is reachable");
                }
                if (!zL[mate]) {
                    zL[mate] = true;
                    queue.addLast(mate);
                }
            }
        }

        List<Integer> reachL = new ArrayList<>();
        List<Integer> reachR = new ArrayList<>();
        List<Integer> coverL = new ArrayList<>();
        List<Integer> coverR = new ArrayList<>();

        for (int u = 0; u < nLeft; u++) {
            if (zL[u]) reachL.add(u);
            else coverL.add(u);
        }
        for (int v = 0; v < nRight; v++) {
            if (zR[v]) {
                reachR.add(v);
                coverR.add(v);
            }
        }

        if (coverL.size() + coverR.size() != size) {
            throw new IllegalStateException("Kőnig check failed");
        }

        return new Result(size, pairLeft, List.copyOf(reachL),
                List.copyOf(reachR), List.copyOf(coverL),
                List.copyOf(coverR));
    }

    public static void main(String[] args) {
        int[][] graph = {
            {0, 1}, {0}, {1}, {2}, {2, 3}, {3, 4}, {}
        };
        Result r = solve(7, 6, graph);

        System.out.println("Kuhn matching size: " + r.matchingSize());
        System.out.println("Kuhn pair left: "
                + Arrays.toString(r.pairLeft()));
        System.out.println("Kuhn Z_L: " + r.zLeft());
        System.out.println("Kuhn Z_R: " + r.zRight());
        System.out.println("Kuhn cover left: " + r.coverLeft());
        System.out.println("Kuhn cover right: " + r.coverRight());
        System.out.println("Kuhn cover size: "
                + (r.coverLeft().size() + r.coverRight().size()));

        Result moved = solve(2, 2,
                new int[][]{{0, 1}, {0}});
        System.out.println("Reassigned pair left: "
                + Arrays.toString(moved.pairLeft()));
    }
}
```

Run:

```bash
javac -encoding UTF-8 KuhnMatchingVertexCoverDemo.java
java KuhnMatchingVertexCoverDemo
```

Stdout:

```text
Kuhn matching size: 5
Kuhn pair left: [1, 0, -1, 2, 3, 4, -1]
Kuhn Z_L: [0, 1, 2, 6]
Kuhn Z_R: [0, 1]
Kuhn cover left: [3, 4, 5]
Kuhn cover right: [0, 1]
Kuhn cover size: 5
Reassigned pair left: [1, 0]
```

### 8.2. Why Can Two Algorithms Return Different Matchings?

Hopcroft–Karp via shortest BFS and Kuhn DFS via vertex/edge order can find **two maximum matchings with different edge sets**. In the example, Hopcroft–Karp leaves L1 free, while Kuhn leaves L2 free.

Yet both have size **5** and recover a minimum vertex cover of size **5**. Do not compare two `pairLeft` arrays element-by-element and conclude one algorithm is wrong; check **validity, maximum size, and valid cover**.

### 8.3. Kuhn Complexity

Since each augmentation may inspect many edges and we try `nL` left vertices, worst-case complexity is commonly written:

`O(nL · E)` (plus initialization/visited-marking cost).

Space `O(V+E)`. Recursion can grow deep on large graphs; if worried about stack overflow, use explicit-stack DFS or Hopcroft–Karp.

**Do not** forget to allocate a fresh `seenRight` for each left-vertex search; retaining a permanent visited array from earlier searches blocks valid future augmenting paths.

## 9. Independent Oracle: Brute-Forcing All Vertex Subsets for Small V

To verify that the recovered cover is genuinely minimum, we can use a method **independent of matching**:

1. Combine vertices into `[L0..L(nL−1), R0..R(nR−1)]`.
2. Iterate over every bitmask representing a vertex subset C.
3. Check for every edge `(u,v)`: the bit of `L_u` or the bit of `R_v` must be 1.
4. Keep the smallest size and count bitmasks achieving that size.

For small `nL+nR`, this serves as an **independent oracle** for testing Hopcroft–Karp, Kuhn, and Kőnig's formula.

There are `2^(nL+nR)` subsets to check, so do not use brute force for large data.

### 9.1. Java 17 — Count and Print All Small Minimum Vertex Covers

Save as **`BipartiteMinVertexCoverBruteOracleDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class BipartiteMinVertexCoverBruteOracleDemo {
    record Cover(List<Integer> left, List<Integer> right) {}
    record Answer(int minimum, List<Cover> optimalCovers) {}

    static Answer enumerate(int nLeft, int nRight, int[][] adj) {
        int n = nLeft + nRight;
        if (nLeft < 0 || nRight < 0
                || n > 16 || adj.length != nLeft) {
            throw new IllegalArgumentException(
                    "Brute force: nLeft+nRight<=16");
        }

        for (int[] row : adj) {
            for (int v : row) {
                if (v < 0 || v >= nRight) {
                    throw new IllegalArgumentException("Bad right ID");
                }
            }
        }

        int best = Integer.MAX_VALUE;
        List<Cover> optimal = new ArrayList<>();

        for (int mask = 0; mask < (1 << n); mask++) {
            int count = Integer.bitCount(mask);
            if (count > best) continue;

            boolean valid = true;
            for (int u = 0; u < nLeft && valid; u++) {
                for (int v : adj[u]) {
                    boolean takeL = (mask & (1 << u)) != 0;
                    boolean takeR = (mask & (1 << (nLeft + v))) != 0;
                    if (!takeL && !takeR) {
                        valid = false;
                        break;
                    }
                }
            }
            if (!valid) continue;

            List<Integer> left = new ArrayList<>();
            List<Integer> right = new ArrayList<>();
            for (int u = 0; u < nLeft; u++) {
                if ((mask & (1 << u)) != 0) left.add(u);
            }
            for (int v = 0; v < nRight; v++) {
                if ((mask & (1 << (nLeft + v))) != 0) right.add(v);
            }

            if (count < best) {
                best = count;
                optimal.clear();
            }
            optimal.add(new Cover(
                    List.copyOf(left), List.copyOf(right)));
        }

        return new Answer(best, List.copyOf(optimal));
    }

    public static void main(String[] args) {
        int[][] sample = {
            {0, 1}, {0}, {1}, {2}, {2, 3}, {3, 4}, {}
        };
        Answer a = enumerate(7, 6, sample);

        System.out.println("Brute minimum size: " + a.minimum());
        System.out.println("Brute optimal count: "
                + a.optimalCovers().size());
        for (Cover c : a.optimalCovers()) {
            System.out.println("Cover L=" + c.left()
                    + " R=" + c.right());
        }

        Answer empty = enumerate(2, 3,
                new int[][]{{}, {}});
        System.out.println("No-edge optimum: " + empty.minimum());

        Answer triangleLikeBipartite = enumerate(2, 2,
                new int[][]{{0, 1}, {0}});
        System.out.println("Reassignment graph optimum: "
                + triangleLikeBipartite.minimum());
    }
}
```

Run:

```bash
javac -encoding UTF-8 BipartiteMinVertexCoverBruteOracleDemo.java
java BipartiteMinVertexCoverBruteOracleDemo
```

Stdout:

```text
Brute minimum size: 5
Brute optimal count: 4
Cover L=[3, 4, 5] R=[0, 1]
Cover L=[4, 5] R=[0, 1, 2]
Cover L=[5] R=[0, 1, 2, 3]
Cover L=[] R=[0, 1, 2, 3, 4]
No-edge optimum: 0
Reassignment graph optimum: 2
```

### 9.2. Why Do All Four Optimal Covers Have Size 5?

The component `{L0,L1,L2,R0,R1}` requires at least **two** cover vertices, and the only size-2 choice is `{R0,R1}`.

The component `{L3,L4,L5,R2,R3,R4}` is a path graph requiring at least **three** cover vertices. There are four ways to choose three vertices, corresponding to the four printed lines. The two isolated vertices L6 and R5 are excluded from optimal solutions.

Multiplying choices across independent components gives total optimal solutions: `1×4=4`.

### 9.3. Complexity and Limits

- Each bitmask must check up to E edges, with `2^V` bitmasks.
- Time: `O(2^V (V+E))` including building solution lists.
- Space: depends on stored optimal covers, up to `O(numberOfOptimalCovers·V)`.
- Restrict `V<=16` for testable demos; **do not** treat this as a general efficient solver.

Brute force uses no matching, so returning the same size 5 independently verifies the main algorithm.

## 10. Validating a Returned Matching and Cover

Do not check only `coverSize==matchingSize` while skipping foundational checks.

### 10.1. Validating the Matching

Given `pairL`, `pairR`:

- If `pairL[u]=v>=0`, then `(u,v)` must be a **real edge** in the input.
- `pairR[v]` must equal u and vice versa.
- No two L vertices match the same R or vice versa.
- `matchingSize` equals the count of u with `pairL[u]!=-1`, and equals the count of v with `pairR[v]!=-1`.
- If proving maximum, no augmenting path remains (or a valid cover of equal size serves as a Kőnig certificate).

### 10.2. Validating the Cover

Use booleans `inCoverL[u]` and `inCoverR[v]`, then:

```text
for every edge (u,v) in E:
    assert inCoverL[u] || inCoverR[v]
```

This is the **exact definition**. If any edge has neither endpoint selected, that list is **not** a vertex cover, even if its size happens to match the matching edge count.

### 10.3. Dual Optimality Certificate

Once verified:

1. M is a **valid** matching of k edges.
2. C is a **valid** vertex cover of k vertices.

Then you do not even need to trust which algorithm computed M: since every cover has `size≥k` and every matching has `size≤k`, both M and C **are optimal**.

This provides an easily auditable certificate in real assignment systems.

### 10.4. Alternating Traversal Is Not Plain BFS Output

BFS over **all edges of the undirected graph** from unmatched L spreads to too many vertices and ignores "matched / unmatched edge" directions. The exact rule is **unmatched edges L→R, matched edges R→L**. Forgetting alternating orientation breaks the recovery formula for C.

## 11. Connection to the Independent Set Problem

An **independent set** I is a vertex set with **no edge connecting any two vertices in I**.

C and `V\C` are related by:

- C is a vertex cover **if and only if** `V\C` is an independent set.
- Thus the complement of a **minimum vertex cover** is a **maximum independent set**.

Hence on every graph:

`α(G) + τ(G) = |V|`,

where α is the maximum independent set size.

Combining with Kőnig's theorem on bipartite graphs:

`α(G) = |L| + |R| − ν(G)`.

The example in section 6 has `|L|+|R|=13`, matching size 5. Therefore maximum independent set size is:

`13−5=8`.

One maximum independent set can be taken directly as the complement of the constructed cover:

`I=Z_L ∪ (R\Z_R)`.

In the example:

`I={L0,L1,L2,L6,R2,R3,R4,R5}`,

which has 8 vertices and no edge connecting any two vertices in I.

**Do not confuse them:** an independent set picks **non-adjacent** vertices, while a vertex cover picks vertices **covering every edge**.

## 12. Connection to Hall's Theorem and Saturating Matchings

A **left-perfect matching** has `nL` edges; it requires `nL<=nR` and every L vertex matched.

**Hall's theorem:** a bipartite graph has a matching covering L if and only if for every subset `X⊆L`,

`|N(X)| ≥ |X|`,

where `N(X)` is the set of R vertices adjacent to at least one vertex in X.

### 12.1. If the Matching Covers All of L

There are no free L vertices to serve as alternating BFS sources, so:

`Z_L=∅`, `Z_R=∅`.

Kőnig's formula returns:

`C=L`, size `nL=|M|`.

This is a **valid** minimum vertex cover because every edge of the bipartite graph touches L; it does not imply `C=L` is the **unique minimum solution**. For example, a two-sided perfect matching may have another cover of the same size, such as picking all of R.

### 12.2. If the Matching Does Not Cover All of L

At least one free left vertex exists; alternating search finds vertices whose edges face contention, reflecting a shortage of slots. Since the matching is maximum, no augmenting path leads to a free R. Reachable and unreachable vertices give the optimal cover formula.

Hall's theorem is typically used to prove existence of assignments for everyone; Kőnig gives the **minimum number of vertices needed to monitor/cover all relations**. They are deeply connected yet answer two different questions.

## 13. Weighted Vertex Cover: Do Not Directly Use the Cardinality Formula

In this lesson, each chosen vertex has **cost 1**. When each vertex u has a **distinct weight/cost** `w(u)≥0`, the objective becomes:

`min Σ_(v∈C) w(v)`.

This is **minimum-weight vertex cover**, not merely minimizing vertex count.

Bipartite star example:

```text
L0 -- R0
L0 -- R1
L0 -- R2
```

Let `cost(L0)=10`, and `cost(R0)=cost(R1)=cost(R2)=1`.

- Fewest-vertex cover: `{L0}`, size 1 but cost 10.
- Minimum-cost cover: `{R0,R1,R2}`, size 3, cost **3**.

Thus the formula from maximum **cardinality** matching optimizes only **vertex count**, not total cost when weights differ.

### 13.1. Reduction: Weighted Bipartite Vertex Cover → Min s–t Cut

With non-negative vertex weights, build a flow network:

1. Add super-source s and super-sink t.
2. For each `L_u`, add arc `s→L_u` of capacity `w(L_u)`.
3. For each bipartite edge `(L_u,R_v)`, add arc `L_u→R_v` of capacity **INF**.
4. For each `R_v`, add arc `R_v→t` of capacity `w(R_v)`.

Choose INF **larger than the sum of all vertex weights**; do not use a too-small fake infinity or overflow when adding.

Given a min-cut `(S,T)`, since an optimal cut never severs an INF arc:

- L vertices in **T** incur cost `w(L)` by cutting s→L.
- R vertices in **S** incur cost `w(R)` by cutting R→t.

Infinite L→R edges enforce the constraint: if L were in S and R in T, the cut would be too expensive. Hence the set:

`C=(L∩T) ∪ (R∩S)`

is an optimal weighted vertex cover.

This is a **min-cut reduction** for weighted bipartite vertex cover, **different** from the alternating BFS formula after unweighted maximum matching. If negative weights are allowed, the model must be reworked; the reduction above assumes **non-negativity**.

## 14. General Graphs: Why Not Blindly Apply Kőnig?

On a three-vertex triangle A—B, B—C, C—A:

- Maximum matching can select only **one edge**, size 1.
- Minimum vertex cover requires **two vertices** to cover all three edges, size 2.

Hence:

`ν=1 < τ=2`.

On **general undirected graphs**, minimum vertex cover is computationally hard (NP-hard); you cannot expect to always obtain an MVC merely from a maximum matching as in bipartite graphs.

However, given a **maximal matching** in any graph, selecting **both endpoints** of every matched edge forms a vertex cover of size ≤2 times optimum. That is a **2-approximation**, not an exact optimum and not Kőnig's formula.

### 14.1. Detecting Whether Input Is Truly Bipartite

If the input does not separate L/R, run **two-coloring** via BFS/DFS:

- Pick color 0 for an unvisited vertex.
- Every edge `(u,v)` requires `color(u) != color(v)`.
- If an edge connects two same-colored vertices ⇒ the graph is **non-bipartite**.

Disconnected graphs still color from every unvisited vertex. Any self-loop makes a graph **non-bipartite** by definition; parallel edges between the two sides do not hinder two-coloring.

Once L/R are separated, map original IDs into `0..nL−1` and `0..nR−1` to run matching.

### 14.2. Bipartite Graphs Need Not Be Connected

Kőnig still holds with multiple components and isolated vertices. There is no need to make the graph connected. The global maximum matching is the union of per-component maximum matchings; the global minimum cover is the union of per-component minimum covers.

## 15. Important Edge Cases

| Case | Correct Behavior |
|---|---|
| No edges | Matching size 0; optimal cover **empty** |
| No L vertices | No edges; empty cover |
| No R vertices | No edges; empty cover |
| Single edge L0—R0 | Matching 1; cover can choose L0 or R0 |
| Isolated L vertex | BFS source if free; never picked for cover |
| Isolated R vertex | Absent from `Z_R`; never picked for cover |
| Matching covers all of L | `Z_L=Z_R=∅`; cover returns all of L |
| Matching not yet maximum | Free R may be reachable; do not claim C is optimal |
| Multiple maximum matchings | Pair arrays differ yet size matches; cover may be same or different |
| Multiple MVCs | Algorithm returns **one** optimal solution, does not list all |
| Duplicate/parallel L–R edges | Does not alter cover definition; deduplicating can speed up |
| Indices L0 and R0 | Two distinct vertices despite sharing number 0 |
| One vertex connected to all R | Can be covered by that single L vertex |
| `nL>nR` | Matching size `≤nR`; cover still found |
| `nR>nL` | Matching size `≤nL`; cover still found |
| Same-side edge present | Input **violates bipartite model** |
| Weighted vertices | Must solve minimum-weight cover, not plain cardinality cover |
| All MVCs required | Harder task; cannot just print one Z from one matching |
| Multiple components | Does not affect correctness; initialize all free L vertices |

### 15.1. How Do Parallel Edges Affect Results?

If multiple edges connect the **same pair `L_u—R_v`**, a vertex cover covers all of them by choosing u or v — identical to a single edge. Copies cannot increase matching size because they share both endpoints.

Adjacency lists can be **deduplicated** for cardinality matching/cover to save time, provided vertex counts remain intact. If a problem asks to count **matchings distinguished by edge ID**, copies may change solution counts; do not deduplicate when edge IDs carry meaning.

### 15.2. Cases `nL=0` or `nR=0`

Matching size 0; all edges absent if input is valid; minimum cover empty. In code, the adjacency array must have `nL` rows; every index v is checked in `[0,nR)`.

If `nR=0` yet adjacency contains an index v, that is an out-of-bounds input; **throw an error** instead of silently ignoring it.

## 16. Common Implementation Mistakes

### Mistake 1 — Confusing maximum with maximal matching

Greedily picking edges until no more can be added guarantees only *maximal*, not necessarily maximum. The vertex-cover formula requires a **maximum matching**. Run Kuhn/Hopcroft–Karp until no augmenting path remains.

### Mistake 2 — Starting BFS from free R

The formula `(L\Z_L) ∪ Z_R` is built via BFS **from free L**. If starting from free R, both the formula and alternating orientation must be symmetrically flipped; the original formula cannot be reused as-is.

### Mistake 3 — Starting from only one free left vertex

Multiple disconnected alternating regions can be missed. Enqueue **all** unmatched L vertices before starting BFS.

### Mistake 4 — Going L→R along matched edges

Standard alternating orientation is **unmatched L→R, matched R→L**. Dropping this rule visits wrong states and corrupts Z.

### Mistake 5 — Going R→L along arbitrary edges

At R, follow only the **matching edge** back to the L vertex paired with R. Traversing unmatched edges backward to L breaks the alternating structure.

### Mistake 6 — Taking `(Z_L)∪(R\Z_R)` as the cover

That is the inverse of Kőnig's formula used here. The right one is **`(L\Z_L)∪Z_R`**.

### Mistake 7 — Picking all BFS-visited vertices

Picking `Z_L ∪ Z_R` is usually excessive or fails to cover all edges; on L you must take the **complement** of reachability.

### Mistake 8 — Confusing vertex count with the vertex list

When a problem asks for the **cover set**, printing only `matchingSize` is incomplete. Output `coverLeft` and `coverRight` when requested.

### Mistake 9 — Failing to rebuild `pairLeft` from `pairRight`

Kuhn may maintain only `pairRight`; for alternating BFS, you need each L's matched edge. Build `pairLeft` before searching so unmatched edges can be identified.

### Mistake 10 — Asymmetric pair arrays

If `pairL[u]=v` while `pairR[v]!=u`, R→L BFS breaks and the matching is invalid. Always update or build both arrays consistently.

### Mistake 11 — Reusing a permanent visited array across Kuhn passes

`seenRight` must be refreshed for each augmenting search from the next L, otherwise valid augmenting paths are skipped.

### Mistake 12 — Claiming the cover is optimal despite reachable free R

A free R reachable from a free L via an alternating path forms an augmenting path. Check and **keep augmenting the matching** instead of using the cover.

### Mistake 13 — Confusing index namespaces

L0 and R0 are vertices on opposite sides; merging them into a single `boolean visited[0]` without an offset or separate arrays causes overwriting.

### Mistake 14 — Mishandling isolated vertices

Isolated vertices still exist in V. Isolated L is an unmatched root; isolated R is unreachable; neither should appear in a minimum cover.

### Mistake 15 — Claiming MVC is always unique

Multiple optimal covers of the same size can exist. Different matchings can also yield different covers; returning one optimal cover suffices unless enumeration is asked.

### Mistake 16 — Thinking Kőnig's theorem holds for any graph

The equality theorem holds for **bipartite graphs**. A triangle is a counterexample: matching 1, cover 2.

### Mistake 17 — Minimizing vertex count when weights exist

A minimum-weight vertex cover may pick **more vertices** for lower total cost. Use the min-cut reduction for weighted covers rather than applying cardinality mechanically.

### Mistake 18 — Failing to verify every edge is covered

`coverSize==matchingSize` is not enough if the matching or cover is invalid. Check `inCoverL[u]||inCoverR[v]` for every real edge.

### Mistake 19 — Confusing vertex cover with edge cover

A vertex cover picks **vertices** to touch every edge. An edge cover picks **edges** to touch every vertex. They are different problems and cannot share the same algorithm by renaming.

### Mistake 20 — Misapplying directed-graph algorithms

This lesson deals with **undirected** bipartite graphs (relations written L→R solely for adjacency storage). If edges are genuinely directed and arc-covering has another definition, re-examine the problem.

### Mistake 21 — Accessing v outside `[0,nR)`

Each row `adj[u]` must hold valid R indices, not unmapped global graph IDs. Enforce input validation.

### Mistake 22 — Not bounding brute force

`2^V` enumeration is infeasible for large V. Use it only as a small-V oracle; production uses matching + alternating BFS.

### Mistake 23 — Omitting BFS layering in Hopcroft–Karp

DFS in each phase must follow shortest-augmenting-path layers to retain `O(E√V)` complexity. Arbitrary traversal may still find matchings yet alters the complexity bound.

### Mistake 24 — Comparing `pairLeft` element-by-element across two algorithms

Multiple maximum matchings may exist. Kuhn and Hopcroft–Karp can pick different pairs while both being optimal. Compare size, validity, and valid optimal cover, not exact array elements.

### Mistake 25 — Assuming greedy selection of the first R suffices

If L0 immediately grabs R0 and L1 only has R0, L1 gets left out; yet L0 can switch to R1 to free R0 for L1. Augmenting paths and re-pairing are needed.

### Mistake 26 — Returning the cover instead of its complement for independent set

A maximum independent set is **`V\C`**, not C. Its optimal size is `V−matchingSize`.

## 17. Essential Test Suite

| Input | Max Matching | One Valid Min Cover | Notes |
|---|---:|---|---|
| L=∅, any R | 0 | ∅ | No edges |
| Any L, R=∅ | 0 | ∅ | No edges |
| L0—R0 | 1 | {L0} or {R0} | Multiple solutions |
| `L0:{R0,R1}`, `L1:{R0}` | 2 | `{L0,L1}` or `{R0,R1}` | Needs reassignment if greedy fails |
| Triangle-like 1,1,2 as a **bipartite graph with no same-side edges** | Per graph | Per graph | Not the 3-vertex triangle |
| Graph with all L matched | nL | All of L | `Z_L=Z_R=∅` |
| Isolated L and R | No increase | Exclude isolated vertices | Maintain exact vertex count |
| Star: one L, many R | 1 | Pick center L | Matching 1 and cover 1 |
| 7L, 6R example in section 6 | 5 | L3,L4,L5,R0,R1 | `Z_L={0,1,2,6}, Z_R={0,1}` |
| Two parallel L0—R0 edges | 1 | L0 or R0 | Duplicates do not increase matching |
| Disconnected graph | Sum of component matchings | Union of component covers | No need to add edges |
| Complete bipartite `K_(p,q)` | `min(p,q)` | Entire smaller side | Multiple choices if p=q |

### 17.1. Randomized Testing with an Oracle

Reliable procedure for small bipartite graphs:

1. Generate small `nL`, `nR`, including 0.
2. Generate adjacency with edges, duplicate edges, disconnected components, and isolated vertices.
3. Run Hopcroft–Karp to obtain `matchingSize`, `coverLeft`, `coverRight`.
4. Run Kuhn independently to compare `matchingSize`.
5. Run brute force over all vertex subsets to get `minimumCoverSize`.
6. Assert `HKmatchingSize == KuhnMatchingSize == bruteMinimumCoverSize`.
7. Verify every edge has an endpoint in the cover and `coverSize==matchingSize`.
8. Verify pair arrays are symmetric and vertex-disjoint.
9. Verify all unmatched L are in `Z_L`, and all reached R are matched.
10. When multiple optima exist, do not require the HK cover to match the first brute-force cover.

**Do not test only perfect matchings.** When every L is matched, cover-reconstruction BFS expands nothing, hiding bugs in alternating-chain handling from unmatched L vertices.

## 18. Practice Exercises and Answers

### Exercise 1 — Definition

What is a vertex cover of a graph?

**Answer:** a set of vertices C such that for every edge `(u,v)`, at least one of u, v belongs to C.

### Exercise 2 — Matching

A matching has three vertex-disjoint edges. Can a vertex cover of size 2 exist?

**Answer:** no, because the three matching edges are vertex-disjoint, each requiring at least one dedicated cover vertex; any cover must have `size≥3`.

### Exercise 3 — Kőnig

A bipartite graph has maximum matching size 7. What is its minimum vertex cover size?

**Answer:** 7.

### Exercise 4 — General Graph

A 3-vertex triangle has maximum matching size 1. Does its minimum vertex cover have size 1?

**Answer:** no; two vertices are needed. Kőnig does not apply to a triangle because it is non-bipartite.

### Exercise 5 — Formula

Given `Z_L={L0,L2}` on `L={L0,L1,L2,L3}`, and `Z_R={R1}` on `R={R0,R1,R2}`. What is a Kőnig cover?

**Answer:** `coverLeft={L1,L3}` and `coverRight={R1}`, size 3, **provided** Z comes from alternating BFS of a maximum matching.

### Exercise 6 — Alternating Edge Direction

When stepping from L to R, do we take a matching edge or a non-matching edge?

**Answer:** **non-matching edge**. When stepping from R to L, take a **matching edge**.

### Exercise 7 — BFS Sources

There are three free left vertices. How many are used as sources?

**Answer:** **all three**, enqueued simultaneously.

### Exercise 8 — Reachable Free R

When alternating BFS reaches an unmatched R, what do we deduce?

**Answer:** an augmenting path exists from a free L to a free R; the matching is not yet maximum.

### Exercise 9 — Main Example

What are the matching size and cover size of the graph in section 6?

**Answer:** both equal **5**.

### Exercise 10 — Sets Z

For the example in section 6, what are `Z_L` and `Z_R`?

**Answer:** `Z_L={0,1,2,6}`, `Z_R={0,1}`.

### Exercise 11 — Cover Result

From Z in section 6, what are `coverLeft` and `coverRight`?

**Answer:** `coverLeft={3,4,5}`, `coverRight={0,1}`.

### Exercise 12 — Isolated Vertex

Does an isolated unmatched L belong to `Z_L`? Is it in the optimal cover?

**Answer:** yes, it belongs to `Z_L` as a root; it is **not** in `coverLeft` because we take `L\Z_L`.

### Exercise 13 — Left-Perfect Matching

If the matching matches every L, what cover does the formula return?

**Answer:** `Z_L=Z_R=∅`, so the cover returns **all of L**, size `nL`.

### Exercise 14 — Non-Unique Matching

Two algorithms return matchings with different pairs yet equal size. Must one be wrong?

**Answer:** no. Check validity and maximum value; maximum matchings need not be unique.

### Exercise 15 — Non-Unique Cover

How many minimum vertex covers (as vertex sets) does the section 6 example have?

**Answer:** **4**.

### Exercise 16 — Edgelss Graph

`nL=3`, `nR=4`, `E=∅`. Minimum cover?

**Answer:** empty set, size 0; all unmatched L belong to `Z_L`.

### Exercise 17 — Star

One L0 connects to 100 R vertices. Maximum matching size and min vertex cover size?

**Answer:** both equal 1; pick L0 as the cover.

### Exercise 18 — Independent Set

A bipartite graph has 20 total vertices and maximum matching size 6. Maximum independent set size?

**Answer:** `20−6=14`.

### Exercise 19 — Weighted Cover

A star has L0 of cost 10 and three R vertices of cost 1 each. Do minimum-cardinality cover and minimum-weight cover differ?

**Answer:** yes: cardinality picks `{L0}` size 1 cost 10; weighted picks all three R size 3 cost 3.

### Exercise 20 — Kuhn Complexity

One augmenting DFS can scan many edges, repeated `nL` times. Standard time bound?

**Answer:** `O(nL·E)` worst case with appropriate DFS structure.

### Exercise 21 — Hopcroft–Karp Complexity

Bipartite graph with V vertices, E edges. Complexities of Hopcroft–Karp matching and cover reconstruction?

**Answer:** matching `O(E√V)`, reconstruction `O(V+E)`.

### Exercise 22 — Two-Coloring

Two-coloring BFS detects an edge with same-colored endpoints; what does this imply?

**Answer:** the graph is not bipartite (under proper traversal coloring); do not apply Kőnig's formula.

### Exercise 23 — Consistent Pairings

If `pairL[2]=4` yet `pairR[4]=1`, is the matching valid?

**Answer:** no; the two arrays are inconsistent and must not be used for reconstruction.

### Exercise 24 — Checking the Cover

`CoverSize` equals `matchingSize`, yet one edge has both endpoints outside C. Is it a minimum vertex cover?

**Answer:** no. It is **not a cover** because that edge is uncovered, even though the count happens to equal the matching size.

### Exercise 25 — Two Parallel Edges

Do two copies of edge L0—R0 raise the maximum matching size to 2?

**Answer:** no; both share the same endpoints, so at most one can enter the matching.

### Exercise 26 — Optimality Certificate

A valid matching has 9 edges and a valid vertex cover has 9 vertices on the same graph. Is brute force needed to verify optimality?

**Answer:** no. Every cover needs at least 9 vertices due to the matching; having a cover of 9 proves it is optimal. Likewise the size-9 matching is maximum.

## 19. Pre-Submission Checklist

1. Is the graph truly **bipartite** or validly two-colored?
2. Are IDs of L and R cleanly separated?
3. Does the graph have **same-side edges** or self-loops? If so, it violates bipartite input.
4. Are **isolated vertices** and unequal partition sizes considered?
5. Is the computed matching **maximum**, not merely maximal?
6. Are `pairLeft` and `pairRight` consistent and vertex-disjoint?
7. Did you verify every matched edge actually exists in input?
8. Did alternating BFS start from **all unmatched L**?
9. Did L→R move only along **unmatched edges**?
10. Did R→L move only along **matched edges**?
11. Did you mark visited before enqueueing to prevent loops?
12. Did you verify no free R is reachable?
13. Did you compute `coverLeft=L\Z_L` correctly?
14. Did you compute `coverRight=Z_R` correctly?
15. Did you distinguish `L0` from `R0` in the output?
16. Did you verify **every edge** has at least one endpoint in the cover?
17. Did you verify `coverSize==matchingSize`?
18. Did you remember output needs only **one** optimal cover, not all covers?
19. When the matching covers all L, is empty Z handled properly?
20. When the graph has no edges, is the cover empty?
21. Did you use boolean arrays to verify coverage in O(E), avoiding slow `List.contains`?
22. For large graphs, did you choose Hopcroft–Karp over Kuhn where performance matters?
23. For small graphs, did you cross-check against an independent minimum brute-force oracle?
24. If vertices have weights, did you switch to **minimum-weight cover** instead of treating cardinality cover as sufficient?
25. If the graph is non-bipartite, did you stop applying Kőnig's theorem?
26. If the problem asks for an independent set, did you take **`V\C`**, not C?
27. If counting solutions by edge ID, did you handle duplicates per definition?
28. Did you distinguish matching cost and reconstruction cost as two separate phases?

**Key takeaway:** Given a **bipartite** graph and a **maximum matching M**, start from **all unmatched L vertices**. Traverse **unmatched edges from L to R**, then **matched edges from R back to L** to compute `Z_L` and `Z_R`. When no augmenting path remains, the result:

`MinimumVertexCover = (L \ Z_L) ∪ Z_R`.

That set covers every edge and has **exactly `|M|` vertices** by Kőnig's theorem; hence it is a **minimum vertex cover**. Do not invert the formula, do not start from only a single free L, do not use a merely maximal matching, and do not apply this result to non-bipartite graphs or **weighted** vertex cover problems without adaptation.
