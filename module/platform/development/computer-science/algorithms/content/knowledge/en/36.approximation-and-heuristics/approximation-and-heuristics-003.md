# Vertex Cover via Endpoints of a Maximal Matching

The **Minimum Vertex Cover** problem on an undirected graph asks for the smallest set of vertices such that **every edge has at least one selected endpoint**. On general graphs, finding an exact optimum is NP-hard; however, there is a simple, fast, provable **2-approximation** algorithm: build a **maximal matching**, then take **all endpoints of the edges in the matching** as the vertex cover.

This lesson, **“Vertex Cover via Endpoints of a Maximal Matching”**, belongs to the **Approximation and Heuristics** section of Computer Science Algorithms. A crucial distinction is that a **maximal matching** does *not* mean a **maximum matching**. A greedy O(n+m) edge scan suffices to produce a maximal matching, and maximality is precisely what guarantees that its endpoints cover all edges. The approximation factor proof relies on the fact that matching edges are pairwise vertex-disjoint: any vertex cover must take at least one vertex from **each** edge in the matching.

The lesson explains the concepts, algorithm, invariants, correctness and factor-2 proofs, tight upper-bound counterexamples, complexity, differences from exact solutions, and key limitations. At the end is a **standalone Java 17+ program**, verified using a **brute-force oracle** on 1,100 labeled simple graphs, 3,000 random graphs allowing parallel edges, and a 20,000-vertex path. The lesson uses **unweighted, undirected, loop-free graphs**; parallel edges are valid and do not change the vertex cover requirement.

## 1. Vertex Cover Problem Formulation

Given an undirected graph G=(V,E), n=|V|, m=|E|. A **vertex cover** is a set C⊆V satisfying:

~~~text
For every edge e=(u,v) in E:
    u is in C or v is in C.
~~~

Optimization problem:

~~~text
OPT(G) = min |C|
         over all valid vertex covers C.
~~~

For example, a single edge (0,1) has two optimal covers: `{0}` or `{1}`, each of size 1. Picking both `{0,1}` is still a valid vertex cover, but **not optimal**.

**You do not need to pick both endpoints of every edge.** A vertex cover only requires **at least one** endpoint from each edge. Thus the problem differs from selecting all vertices of positive degree; that set trivially covers every edge, yet can be far larger than a good solution.

When E is empty, the empty set is a valid vertex cover, OPT=0. Isolated vertices (degree 0) never need to be in an optimal vertex cover.

## 2. Vertex Cover, Matching, and Independent Set

Three concepts often appear together:

- **Vertex cover C:** every edge has at least one endpoint in C.
- **Matching M:** a set of edges **pairwise sharing no vertices**.
- **Independent set I:** no edge has both endpoints in I.

A set C is a vertex cover **if and only if** V\C is an independent set. If there exists an edge (u,v) with both u,v outside C, that edge is uncovered; conversely if V\C is independent then every edge must have an endpoint in C.

Hence:

~~~text
minimum vertex cover size
  = n - maximum independent set size.
~~~

This is an optimization equivalence, not an efficient way to compute either on general graphs: maximum independent set is also hard in general.

Matchings, on the other hand, provide an **easily computable lower bound** for vertex cover, because matching edges share no endpoints. This relationship is exploited by the approximation algorithm.

## 3. What Is a Matching?

A matching M⊆E is a set of edges such that **no two edges in M share a vertex**.

Example on the path 0–1–2–3:

~~~text
E = {(0,1),(1,2),(2,3)}.

M1 = {(0,1),(2,3)}
is a matching with 2 edges.

M2 = {(1,2)}
is a matching with 1 edge.
~~~

Both (0,1) and (1,2) cannot be in a matching together because they share vertex 1.

A matching differs from a vertex cover: a matching picks pairwise vertex-disjoint **edges**, whereas a vertex cover picks **vertices** so that all edges are covered. Using a matching to build a vertex cover is a **solution construction** from an easily computed structure, not an equivalence between the two definitions.

## 4. Maximal Matching vs. Maximum Matching

**Maximal matching** means a matching to which **no other edge** can be added while preserving vertex-disjointness. This is optimal under **inclusion**: the current matching cannot be extended by adding any single edge.

**Maximum matching** means a matching with the **largest number of edges** among all matchings in the graph. This is optimal by **size**.

Every maximum matching is maximal. The converse is **false**.

Counterexample on the path 0–1–2–3 when edges are scanned in order:

~~~text
(1,2), (0,1), (2,3).
~~~

Edge (1,2) is picked first. Both remaining edges touch an already-used endpoint, so neither can be added; M={(1,2)} is **maximal** with one edge. Yet M'={(0,1),(2,3)} has **two edges**, which is larger. Thus M is not maximum.

This algorithm **only requires a maximal matching**, because edge coverage and the factor-2 bound do not require solving maximum matching. Accidentally conflating “maximal” with “maximum” can mislead learners into thinking complex matching algorithms are needed before obtaining an approximate cover.

## 5. 2-Approximation Algorithm from Matching Endpoints

Idea:

~~~text
ApproxVertexCover(G):
    matched[v] = false for every v.
    M = []

    scan each edge (u,v) once:
        if matched[u] == false
           and matched[v] == false:
            add (u,v) to M
            matched[u] = true
            matched[v] = true

    C = {v in V : matched[v] == true}
    return C along with matching M.
~~~

A single pass over the edges suffices. Upon encountering an edge whose endpoints are both unused by the matching, we **select it immediately**. If at least one endpoint is already used, it cannot enter the matching because it would share a vertex.

For each chosen edge, **both endpoints** are marked and end up in C. This construction ensures |C|=2|M| in loop-free graphs.

The algorithm does not pick highest-degree vertices, search for augmenting paths, run BFS/DFS, or solve integer programming. It is a **greedy, approximate, deterministic (given edge order)** algorithm well-suited as a baseline.

## 6. Invariant of the Edge-Scan Loop

After processing the first t edges:

1. M is always a matching: every vertex belongs to **at most one edge of M**.
2. `matched[v]` is true if and only if v is an endpoint of an edge in M.
3. Every edge processed so far has **at least one marked endpoint**.

Proof by induction:

- Initially M is empty, all `matched` entries are false, and no edges have been processed, so all three statements hold.
- When encountering (u,v) with both unmarked, adding the edge and marking both endpoints ensures no earlier edge in M uses u or v, keeping M valid. The new edge has both endpoints marked.
- If at least one endpoint is already marked, skipping the edge leaves it covered by an already-marked endpoint. Other states remain unchanged.

Once all edges are scanned, the third invariant states that **every edge is covered**. Because the algorithm never unmarks a vertex, a covered edge never becomes uncovered.

## 7. Proof That the Resulting Matching Is Maximal

Suppose after termination there still exists an edge e=(u,v) that could be added to M while keeping it a valid matching.

Then **neither u nor v is an endpoint of any edge in M**, meaning `matched[u]=matched[v]=false` at termination. Because `matched` only transitions from false to true, both endpoints were also unmarked when e was scanned.

By the algorithm's rule, e **must have been added** to M when scanned. Contradiction.

Therefore **no edge remains with both endpoints unmatched**, and M is a **maximal matching**.

This is a very useful equivalence:

~~~text
Matching M is maximal
  <=> there is no edge (u,v)
      with both u and v unmatched by M.
~~~

This condition can be verified simply by scanning the edges again, without a maximum matching algorithm.

## 8. Proof That the Endpoint Set Is a Vertex Cover

Let:

~~~text
C = { all endpoints of edges in M }.
~~~

Suppose there is an **uncovered** edge (u,v). Then u∉C and v∉C, meaning neither u nor v is matched by M.

We could add (u,v) to M while keeping it a matching, since it shares no vertices with any selected edge. This **contradicts the maximality** of M.

Hence every edge has at least one endpoint in C; C is a valid vertex cover.

The critical property is **maximality**, not maximum size. Taking the endpoints of an **arbitrary non-maximal** matching may leave an edge between two unmatched vertices uncovered.

For example, E={(0,1),(2,3)}, M={(0,1)}. The endpoints {0,1} do not cover edge (2,3); because M is not maximal, the algorithm is not allowed to stop there.

## 9. Lower Bound on OPT from a Matching

Let M consist of k edges:

~~~text
M = {e1,e2,...,ek}.
~~~

Because M is a matching, edges ei are **pairwise vertex-disjoint**. Any valid vertex cover C* must pick at least one endpoint from each ei.

Since no single vertex can cover two distinct edges of M (as they share no vertices), the number of vertices in C* is at least k:

~~~text
|C*| >= k = |M|.
~~~

In particular, for an optimal C*:

~~~text
OPT(G) >= |M|.
~~~

This lower bound holds for **any matching**, whether maximal or not. We do not need to know the actual OPT to obtain a certificate that the best solution cannot be smaller than the number of edges in M.

## 10. Proof of Approximation Factor 2

Matching M has k pairwise vertex-disjoint edges. Each edge contributes **exactly two distinct vertices** to C, so:

~~~text
|C| = 2|M|.
~~~

From the matching lower bound:

~~~text
|M| <= OPT(G).
~~~

It follows that:

~~~text
|C| = 2|M| <= 2*OPT(G).
~~~

Combined with C already being proven a valid vertex cover, we have a **2-approximation algorithm**:

~~~text
OPT(G) <= |C| <= 2*OPT(G).
~~~

No optimal solver, randomization, or bipartiteness is needed. Both halves of the proof must work together:

1. **Maximal matching** ⇒ endpoints cover every edge.
2. **Matching (vertex-disjoint edges)** ⇒ every cover needs at least |M| vertices.

With only (1), we have a valid solution but no good bound; with only (2), we have a lower bound but no cover construction.

When OPT=0 (edgeless graph), the algorithm returns empty C. The inequality still holds; the **ratio |C|/OPT** must not be computed as it is 0/0, so use the inequality form when handling degenerate cases.

## 11. Sharp Example: A Single Edge Hits Ratio 2

Graph:

~~~text
V={0,1}.
E={(0,1)}.
~~~

Greedy matching immediately selects edge (0,1). Endpoint set:

~~~text
M={(0,1)}.
C={0,1}.
|C|=2.
~~~

Yet picking just one endpoint, such as {0}, already covers the edge; since the graph has an edge, OPT=1.

~~~text
|C|/OPT = 2/1 = 2.
~~~

Thus the approximation bound **2 is tight** for the rule that always takes **both endpoints of every matching edge**: no constant smaller than 2 can be proved across all inputs of this algorithm.

This **does not say** every vertex cover approximation algorithm must hit ratio 2 on all graph classes, nor that finding an optimal vertex cover is always infeasible for small n.

## 12. Star Example: Cover Needs Only the Center

Consider a star graph with center 0 and five leaves 1..5:

~~~text
E={(0,1),(0,2),(0,3),(0,4),(0,5)}.
~~~

If the input starts with (0,1), greedy matching picks that edge, marking 0 and 1. All remaining edges touch 0 and cannot enter the matching.

~~~text
M={(0,1)}.
C={0,1}.
|C|=2.
~~~

Yet selecting just the **center {0}** covers all five edges, so OPT=1. Again the ratio is 2.

The star example illustrates the difference between an **approximation guarantee** and **structure-specific optimization**: a heuristic picking highest-degree vertices might achieve size 1 here, yet that does not mean such a heuristic automatically carries a strong worst-case guarantee on all graphs.

## 13. Six-Vertex Path Example

Given the path:

~~~text
0--1--2--3--4--5.
~~~

Scanning edges in order:

~~~text
(0,1),(1,2),(2,3),(3,4),(4,5).
~~~

The algorithm selects:

~~~text
M={(0,1),(2,3),(4,5)}.
~~~

All six vertices are matching endpoints:

~~~text
C={0,1,2,3,4,5}, |C|=6.
~~~

Yet the path can be covered by {1,3,5} with **3 vertices**. M also has three vertex-disjoint edges, so no cover can have fewer than 3 vertices; hence OPT=3.

Once again:

~~~text
|C| = 6 = 2*OPT.
~~~

This is a counterexample to thinking greedy steps automatically prune unnecessary vertices. The method intentionally **takes both endpoints** in exchange for simplicity, speed, and an easy proof, rather than solving exactly.

## 14. Maximal-But-Not-Maximum Example

Consider a four-vertex path, but with input edge order:

~~~text
(1,2), (0,1), (2,3).
~~~

At the start, greedy picks (1,2). Both next edges share a matched endpoint and are skipped:

~~~text
M={(1,2)}, |M|=1.
C={1,2}, |C|=2.
~~~

There is a larger matching:

~~~text
M'={(0,1),(2,3)}, |M'|=2.
~~~

So the greedy matching is **maximal** yet **not maximum**. Nevertheless C={1,2} is a valid vertex cover (touching all three edges) and OPT=2. The solution in this example happens to be **optimal** even though the matching is not maximum.

There is no implication that a smaller maximal matching automatically produces a better vertex cover. Cover optimality depends on graph structure and edge order, while the **2-approx guarantee always holds**.

## 15. Edge Order Affects the Answer, Not the Guarantee

Greedy matching depends on edge order. Picking an edge early can block many other edges; scanning in another order can yield a matching of different size, leading to a cover of different size.

For example, on path 0–1–2–3:

- Scanning (1,2) first: 1-edge matching, 2-vertex cover.
- Scanning (0,1), (2,3) first: 2-edge matching, 4-vertex cover.

**Both are maximal**, and both covers are valid and satisfy |C|≤2 OPT. The algorithm does not require the largest matching; more matching edges actually make the endpoint cover **larger**, not better, for this method.

For deterministic output, preserve the input edge order and the same selection rule. For heuristic experiments, one can vary edge order or prune redundant vertices afterward, but one must clearly separate the **baseline algorithm with guarantee** from post-processing enhancements outside the standard construction.

## 16. Graphs with Parallel Edges and Isolated Vertices

In a **loop-free undirected multigraph**, copies of edge (u,v) and (v,u) both require at least one of u,v to be selected; the set-level covering constraint is identical.

Therefore:

- **Multiple copies** between the same two vertices do not change whether that pair is covered.
- Greedy picks the first copy if both endpoints are free; subsequent copies cannot enter the matching because both endpoints are marked.
- The bound |M|≤OPT and 2-approx still hold, since matchings cannot share endpoints.
- **Isolated vertices** appear in no edges; greedy never marks or adds them to the cover.

For instance, E={(0,1),(0,1),(1,0)} on n=3 has a 1-edge matching and cover {0,1}; isolated vertex 2 is not chosen. OPT=1, so ratio 2.

**Self-loops are an exception:** for edge (v,v), a vertex cover must contain v. The standard matching notion here requires each edge to have **two distinct endpoints**, and |C|=2|M| cannot be applied verbatim with loops. To keep the contract clean, the program **rejects self-loops** via `IllegalArgumentException` rather than handling them silently.

## 17. Why It Does Not Apply Directly to Weighted Vertex Cover

The problem here assigns **each vertex cost 1**. If each vertex v has positive weight w(v), the objective becomes:

~~~text
min sum of w(v) over chosen vertices,
such that every edge is covered.
~~~

Taking both endpoints of a maximal matching **no longer guarantees a factor of 2 in total weight**.

Star graph counterexample:

~~~text
Center 0 has weight w(0)=1.
Each leaf i has weight w(i)=W, W very large.

Greedy matching picks (0,1).
Two-endpoint cover = {0,1}, cost 1+W.

Optimal solution picks only {0}, cost 1.
~~~

The ratio **1+W** can be arbitrarily large, so this simple rule has no factor-2 guarantee in the weighted setting.

To approximate **weighted vertex cover**, different algorithms and proofs are required, such as **LP relaxation/dual** or **primal-dual** methods. Never transfer |C|=2|M| verbatim from vertex count to total weight.

## 18. Relation to Bipartite Graphs and Kőnig's Theorem

For **bipartite** graphs, Kőnig's theorem gives:

~~~text
Minimum vertex cover size
  = maximum matching size.
~~~

This allows solving Minimum Vertex Cover **exactly** in polynomial time on bipartite graphs by finding a **maximum matching** and constructing an appropriate cover.

However, **taking all endpoints of a maximum matching** still typically produces 2|M| vertices, not the optimal |M|-vertex cover. Constructing the optimal cover requires alternating-path/reachability structure from the matching, not merely taking all endpoints.

The algorithm in this lesson does not exploit bipartiteness, so it works on general graphs with a 2-approx guarantee. When the problem guarantees bipartiteness and demands exact optimality, a maximum-matching + Kőnig construction may be preferable.

## 19. Complexity of Greedy Matching and Vertex Cover

Given an in-memory graph with n vertices and m edges:

- Creating array `matched[n]`: O(n) time/space.
- Scanning each edge once: O(m) time; each step checks two booleans and possibly appends an edge to a list.
- Scanning `matched` to output the cover in ascending label order: O(n).
- The matching list has at most floor(n/2) edges.

Hence:

~~~text
Time: O(n+m).
Extra space: O(n+|M|), excluding the input edge list.
Matching edge count: |M| <= floor(n/2).
Cover size: |C|=2|M| <= n.
~~~

No edge sorting, maximum matching, DSU, or subset enumeration is required. This is why the algorithm is very fast even with large vertex/edge counts.

If the graph is streamed, one still needs `matched` and (if a certificate must be returned) the matching edges; storing all of E is not strictly required to produce a solution. Still, the demo program takes a `Graph` holding an immutable `List<Edge>` for convenient testing.

## 20. Brute-Force Optimal Search Only for Testing

For small n, exact Minimum Vertex Cover can be found by **enumerating all subsets of V**. For each bitmask from 0 to 2^n−1:

1. Decode the mask into vertex set C.
2. Check that every edge (u,v) has u or v in C.
3. If valid and |C| is smaller than best, update.

~~~text
ExactMinCover(G):
    best=n+1.
    for each mask in [0,2^n):
        if popcount(mask) >= best:
            skip.
        if every edge has at least one endpoint in mask:
            best = popcount(mask).
    return best.
~~~

This solver is inefficient for large n because there are 2^n subsets. However, it **does not use greedy matching**, making it an ideal **independent oracle** for testing small graphs.

When n=0, the only mask is 0 and the empty set is a cover; the oracle returns 0. In the demo, `exactMinimumCover` allows n≤15 to avoid exponential blowup.

## 21. Complete Java 17+ Code

Save the following program as **MaximalMatchingVertexCover.java**. It is self-contained, using Java records and `java.util` classes with no external dependencies.

Key APIs:

- `Edge(u,v)`: represents an undirected edge by two endpoints; each `List` element is one edge copy.
- `Graph(vertices,edges)`: validates vertex count, endpoint labels, and **rejects self-loops**; copies the edge list immutably.
- `Solution(matching,cover)`: certificate consisting of chosen matching edges and sorted cover vertex list.
- `approximate`: **the main approximation algorithm**; single edge scan, no oracle used.
- `exactMinimumCover`: enumerates all masks for n≤15 to verify optimality.
- `assertCertificate`: checks that the matching is valid and maximal, the cover equals the matching endpoints, no edge is uncovered, and |C|=2|M|.
- `check`: verifies |M|≤OPT≤|C|≤2 OPT.
- `verify`: generates all simple graphs exhaustively, seeded multigraphs, a large path test, and invalid-input tests.

Determinism: greedy scans edges in the **exact order stored in `Graph.edges()`**; the cover output is built via v=0..n−1 so it is sorted ascending. The matching lists selected edges in order of appearance.

~~~java
import java.util.*;

public final class MaximalMatchingVertexCover {
    private MaximalMatchingVertexCover() {}

    public record Edge(int u, int v) {}

    public record Graph(int vertices, List<Edge> edges) {
        public Graph {
            if (vertices < 0 || edges == null) {
                throw new IllegalArgumentException("invalid graph");
            }
            for (Edge e : edges) {
                if (e == null || e.u() < 0 || e.v() < 0
                        || e.u() >= vertices || e.v() >= vertices
                        || e.u() == e.v()) {
                    throw new IllegalArgumentException(
                            "invalid endpoint or self-loop");
                }
            }
            edges = List.copyOf(edges);
        }
    }

    public record Solution(List<Edge> matching, List<Integer> cover) {
        public Solution {
            matching = List.copyOf(matching);
            cover = List.copyOf(cover);
        }
    }

    private static Graph graph(int n, int... endpoints) {
        if (endpoints.length % 2 != 0) {
            throw new IllegalArgumentException("odd number of endpoints");
        }
        List<Edge> edges = new ArrayList<>();
        for (int i = 0; i < endpoints.length; i += 2) {
            edges.add(new Edge(endpoints[i], endpoints[i + 1]));
        }
        return new Graph(n, edges);
    }

    public static Solution approximate(Graph graph) {
        if (graph == null) {
            throw new IllegalArgumentException("null graph");
        }
        boolean[] matched = new boolean[graph.vertices()];
        List<Edge> matching = new ArrayList<>();
        for (Edge e : graph.edges()) {
            int u = e.u(), v = e.v();
            if (!matched[u] && !matched[v]) {
                matched[u] = true;
                matched[v] = true;
                matching.add(e);
            }
        }
        List<Integer> cover = new ArrayList<>();
        for (int v = 0; v < matched.length; v++) {
            if (matched[v]) cover.add(v);
        }
        return new Solution(matching, cover);
    }

    public static int exactMinimumCover(Graph graph) {
        if (graph == null || graph.vertices() > 15) {
            throw new IllegalArgumentException(
                    "exact oracle supports at most 15 vertices");
        }
        int n = graph.vertices();
        int best = n + 1;
        int limit = 1 << n;
        for (int mask = 0; mask < limit; mask++) {
            int count = Integer.bitCount(mask);
            if (count >= best) continue;
            boolean allCovered = true;
            for (Edge e : graph.edges()) {
                boolean hasU = ((mask >>> e.u()) & 1) == 1;
                boolean hasV = ((mask >>> e.v()) & 1) == 1;
                if (!hasU && !hasV) {
                    allCovered = false;
                    break;
                }
            }
            if (allCovered) best = count;
        }
        if (best == n + 1) {
            throw new AssertionError("every graph has a vertex cover");
        }
        return best;
    }

    private static void assertCertificate(Graph graph, Solution solution) {
        int n = graph.vertices();
        boolean[] isMatched = new boolean[n];
        for (Edge e : solution.matching()) {
            if (!graph.edges().contains(e)
                    || isMatched[e.u()] || isMatched[e.v()]) {
                throw new AssertionError("not a matching in the graph");
            }
            isMatched[e.u()] = true;
            isMatched[e.v()] = true;
        }

        boolean[] inCover = new boolean[n];
        int last = -1;
        for (int v : solution.cover()) {
            if (v <= last || v < 0 || v >= n) {
                throw new AssertionError("invalid/unsorted/duplicate cover");
            }
            inCover[v] = true;
            last = v;
        }

        for (int i = 0; i < n; i++) {
            if (inCover[i] != isMatched[i]) {
                throw new AssertionError("cover differs from matching endpoints");
            }
        }
        for (Edge e : graph.edges()) {
            if (!inCover[e.u()] && !inCover[e.v()]) {
                throw new AssertionError("edge not covered");
            }
            if (!isMatched[e.u()] && !isMatched[e.v()]) {
                throw new AssertionError("matching not inclusion-maximal");
            }
        }
        if (solution.cover().size() != 2 * solution.matching().size()) {
            throw new AssertionError("wrong endpoint count");
        }
    }

    private static void check(Graph graph) {
        Solution solution = approximate(graph);
        assertCertificate(graph, solution);
        int optimum = exactMinimumCover(graph);
        if (solution.matching().size() > optimum
                || solution.cover().size() > 2 * optimum
                || solution.cover().size() < optimum) {
            throw new AssertionError("2-approx inequality failed: graph="
                    + graph + " cover=" + solution.cover()
                    + " optimum=" + optimum);
        }
    }

    private static void expectInvalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    public static void verify() {
        int exhaustive = 0;
        for (int n = 0; n <= 5; n++) {
            List<Edge> potential = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    potential.add(new Edge(u, v));
                }
            }
            for (int mask = 0; mask < (1 << potential.size()); mask++) {
                List<Edge> edges = new ArrayList<>();
                for (int i = 0; i < potential.size(); i++) {
                    if ((mask & (1 << i)) != 0) {
                        edges.add(potential.get(i));
                    }
                }
                check(new Graph(n, edges));
                exhaustive++;
            }
        }

        Random rng = new Random(4722026L);
        int randomized = 0;
        for (int trial = 0; trial < 3000; trial++) {
            int n = rng.nextInt(11);
            int m = n < 2 ? 0 : rng.nextInt(31);
            List<Edge> edges = new ArrayList<>();
            for (int i = 0; i < m; i++) {
                int u = rng.nextInt(n);
                int v = rng.nextInt(n - 1);
                if (v >= u) v++;
                edges.add(new Edge(u, v));
                if (trial % 13 == 0 && i % 7 == 0) {
                    edges.add(new Edge(v, u));
                }
            }
            check(new Graph(n, edges));
            randomized++;
        }

        Graph singleEdge = graph(2, 0, 1);
        Graph star = graph(6, 0, 1, 0, 2, 0, 3, 0, 4, 0, 5);
        Graph pathSix = graph(6, 0, 1, 1, 2, 2, 3,
                                3, 4, 4, 5);
        Graph notMaximum = graph(4, 1, 2, 0, 1, 2, 3);
        check(singleEdge);
        check(star);
        check(pathSix);
        check(notMaximum);
        check(graph(0));
        check(graph(1));
        check(graph(4));
        check(graph(3, 0, 1, 0, 1, 1, 0));
        if (approximate(star).cover().size() != 2
                || exactMinimumCover(star) != 1
                || approximate(pathSix).cover().size() != 6
                || exactMinimumCover(pathSix) != 3
                || approximate(notMaximum).matching().size() != 1
                || exactMinimumCover(notMaximum) != 2) {
            throw new AssertionError("examples inconsistent");
        }

        List<Edge> largeEdges = new ArrayList<>();
        for (int i = 0; i < 19999; i++) {
            largeEdges.add(new Edge(i, i + 1));
        }
        Graph large = new Graph(20000, largeEdges);
        Solution largeSolution = approximate(large);
        assertCertificate(large, largeSolution);
        if (largeSolution.matching().size() != 10000
                || largeSolution.cover().size() != 20000) {
            throw new AssertionError("large path size mismatch");
        }

        expectInvalid(() -> approximate(null));
        expectInvalid(() -> graph(-1));
        expectInvalid(() -> graph(2, 0, 2));
        expectInvalid(() -> graph(3, 1, 1));
        expectInvalid(() -> graph(2, 0));
        expectInvalid(() -> new Graph(2, null));
        expectInvalid(() -> new Graph(2, Arrays.asList((Edge) null)));
        expectInvalid(() -> exactMinimumCover(graph(16)));

        System.out.println("Exhaustive simple graphs: "
                + exhaustive + " PASS");
        System.out.println("Seeded graphs with parallel/reversed edges: "
                + randomized + " PASS");
        System.out.println("Large path n=20000: matching=10000 cover=20000 PASS");
        System.out.println("Certificates, bounds and invalid inputs: PASS");
    }

    public static void main(String[] args) {
        Graph singleEdge = graph(2, 0, 1);
        Graph star = graph(6, 0, 1, 0, 2, 0, 3, 0, 4, 0, 5);
        Graph pathSix = graph(6, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5);
        Graph notMaximum = graph(4, 1, 2, 0, 1, 2, 3);
        System.out.println("Single edge: cover="
                + approximate(singleEdge).cover()
                + " optimum=" + exactMinimumCover(singleEdge));
        System.out.println("Star: cover=" + approximate(star).cover()
                + " optimum=" + exactMinimumCover(star));
        System.out.println("Path six: cover=" + approximate(pathSix).cover()
                + " optimum=" + exactMinimumCover(pathSix));
        System.out.println("Maximal not maximum: matching size="
                + approximate(notMaximum).matching().size()
                + " (another matching has size 2)");
        System.out.println("Empty graph: cover="
                + approximate(graph(0)).cover());
        verify();
    }
}
~~~

Compile and run on JDK 17 or higher:

~~~bash
javac MaximalMatchingVertexCover.java
java MaximalMatchingVertexCover
~~~

**Exact stdout observed when running:**

~~~text
Single edge: cover=[0, 1] optimum=1
Star: cover=[0, 1] optimum=1
Path six: cover=[0, 1, 2, 3, 4, 5] optimum=3
Maximal not maximum: matching size=1 (another matching has size 2)
Empty graph: cover=[]
Exhaustive simple graphs: 1100 PASS
Seeded graphs with parallel/reversed edges: 3000 PASS
Large path n=20000: matching=10000 cover=20000 PASS
Certificates, bounds and invalid inputs: PASS
~~~

The output shows the single-edge, star, and six-vertex path examples hitting ratio 2; the 4-vertex example illustrates maximal-but-not-maximum; the PASS groups are printed after all checks finish.

## 22. Exhaustive Testing of 1,100 Simple Graphs

A loop-free simple undirected graph with n labeled vertices has n(n−1)/2 potential edges. Each edge can be present or absent, so the number of labeled graphs is:

~~~text
2^[n(n−1)/2].
~~~

The program tests **every** graph for n from 0 to 5:

| n | Potential Edges | Number of Graphs |
| ---: | ---: | ---: |
| 0 | 0 | 1 |
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 3 | 8 |
| 4 | 6 | 64 |
| 5 | 10 | 1024 |
| **Total** | | **1100** |

For each graph, `check` computes the approximate solution, verifies matching and cover certificates, and uses the oracle over all vertex subsets to find the true OPT. Independent checks verify:

~~~text
M is a valid matching in E.
M is inclusion-maximal.
C equals the endpoint set of M.
Every edge of G is covered.
|M| <= OPT <= |C| <= 2*OPT.
~~~

Program result: **1,100 graphs PASS**.

## 23. Testing 3,000 Random Graphs with Parallel Edges

The test suite uses **`Random(4722026L)`** to generate 3,000 graphs. Each graph picks n uniformly from **0..10**; if n<2, m=0; if n≥2, the initial edge count is random from **0..30**.

Each edge is generated with two **distinct** vertices, so there are no self-loops. Endpoint pairs may repeat; some cases also add reversed edges to confirm duplicates do not break algorithm validity.

Since n≤10, the 2^n oracle is fast enough. For each graph, the suite runs full checks:

- Matching shares no vertices.
- No edge remains with both endpoints unused by the matching (**maximality**).
- Cover equals all matching endpoints, sorted ascending without duplicates.
- Every edge is covered.
- Size compared against exact OPT from bitmask enumeration, verifying the 2-approx bound.

All **3,000 cases PASS** in the executed program. This tests the chosen seed and domain, not a substitute for the mathematical proof.

## 24. Scalability Test on 20,000 Vertices

To verify that the greedy routine does not depend on the exponential oracle, the program builds a **20,000-vertex path**:

~~~text
V={0,1,...,19999}.
E={(0,1),(1,2),...,(19998,19999)}.
~~~

Scanning edges from left to right selects:

~~~text
(0,1),(2,3),...,(19998,19999).
~~~

There are **10,000 matching edges**, so the cover has **20,000 endpoints**. Although this cover is larger than the path's minimum cover, it is valid and hits the bound of 2.

The large test **does not run the brute-force oracle**: it verifies only the matching/cover certificate and expected sizes. This avoids tying the linear-time main algorithm to exponential test code.

## 25. Common Implementation Mistakes

1. **Confusing maximal with maximum**, thinking one must find the largest matching before getting an approximate cover.
2. **Stopping with a non-maximal matching**, leaving edges with both endpoints uncovered.
3. **Adding two matching edges sharing a vertex**, breaking the |M|≤OPT bound.
4. **Marking only one endpoint** of a chosen edge, so `matched` no longer represents a matching.
5. **Taking an arbitrary single endpoint from each edge of M** and expecting full edge coverage, even though the proof requires both endpoints.
6. **Taking all endpoints of all edges in G** instead of only edges in M, yielding an overly large cover.
7. **Assuming a maximal matching always has maximum size** on paths or bipartite graphs.
8. **Using cover vertex count as matching edge count**, forgetting |C|=2|M| (for loop-free edges).
9. **Applying the unweighted 2-guarantee to weighted instances**, failing because cost can diverge arbitrarily.
10. **Failing to handle edgeless graphs**, dividing |C|/OPT when both are 0.
11. **Adding isolated vertices to the cover** even though the matching does not touch them.
12. **Allowing self-loops without adjusting the matching definition and proof**, causing miscounts.
13. **Thinking parallel edges require picking more vertices**, whereas a single endpoint covers all copies.
14. **Confusing vertex cover with edge cover**, which is a different problem.
15. **Confusing vertex cover with dominating set**, which has different constraints.
16. **Confusing vertex cover with independent set**, forgetting their complement relation.
17. **Saying factor 2 means an additive error of 2 vertices**, when it is a **multiplicative** bound |C|≤2 OPT.
18. **Saying the algorithm always returns exactly twice OPT**, whereas many graphs/orders yield ratios below 2.
19. **Skipping cover validity checks in tests**, checking only size against 2 OPT.
20. **Using another greedy algorithm's output as an oracle**, since both could be wrong.
21. **Ignoring edge-ordering rules**, causing results to vary across input reads.
22. **Taking both endpoints of a maximum matching and claiming optimality on bipartite graphs**, which fails without constructing the cover via Kőnig's theorem.
23. **Reporting O(2^n) complexity for greedy**, confusing it with the exact oracle.
24. **Taking the complement of an approximate cover and claiming a maximum independent set**, which is false.
25. **Failing to validate vertex labels are in [0,n)**, corrupting the `matched` array.
26. **Ignoring nulls in Graph**, causing uncontrolled `NullPointerException`s.
27. **Shuffling edges without reporting seed/order**, making heuristic tests non-reproducible.
28. **Evaluating performance only on very sparse graphs**, omitting long paths and dense graphs.
29. **Assuming every approximation algorithm is merely an unguaranteed heuristic**, ignoring this method's factor-2 proof.
30. **Thinking a 2-approx theorem eliminates the need for certificate checks**, when implementation bugs can still emit invalid covers.

## 26. Practice and Extension Exercises

**Exercise 1 — Definitions:** rewrite vertex cover, matching, maximal matching, and maximum matching in set notation. Find an example where M is maximal but not maximum.

**Exercise 2 — Hand Trace:** on the path 0–1–2–3, trace greedy under two different edge orders and determine the matching, cover, and OPT.

**Exercise 3 — Maximality Proof:** use the monotonicity invariant of `matched` to prove no edge can have both endpoints unmatched upon termination.

**Exercise 4 — Cover Proof:** suppose an edge is uncovered by all matching endpoints; deduce it could be added to M and contradict maximality.

**Exercise 5 — Lower Bound:** given k pairwise vertex-disjoint matching edges, prove every cover has at least k vertices.

**Exercise 6 — Factor 2:** combine the two proofs to deduce OPT≤|C|=2|M|≤2 OPT. Explain the OPT=0 case.

**Exercise 7 — Tightness:** on a single edge or star graph, compute the algorithm's ratio and prove the bound 2 cannot be improved for always taking both matching endpoints.

**Exercise 8 — Multigraphs:** add multiple copies of (0,1) and (1,0) to a graph. Explain why OPT and coverage remain unchanged.

**Exercise 9 — Weights:** set w(center)=1, w(leaf)=1000 on a star graph. Why are matching endpoints no longer a weighted 2-approx?

**Exercise 10 — Bipartite:** on a small bipartite graph, find a maximum matching and a minimum vertex cover of equal size by Kőnig's theorem; compare with taking both endpoints of the matching.

**Exercise 11 — Oracle:** write a bitmask enumerator for n≤15, verify every edge, find minimum OPT, and compare with greedy.

**Exercise 12 — Exhaustive:** generate all labeled simple graphs for n=0..5 and verify certificates, approximation bounds, and empty inputs.

**Exercise 13 — Certificate Checker:** given `Solution(matching,cover)`, write an independent checker verifying matching validity, maximality, cover validity, and |C|=2|M| without calling `approximate`.

**Exercise 14 — Stress:** construct a 20,000-vertex path and a 20,000-vertex star graph, and measure matching size and runtime. Avoid running brute force on these inputs.

**Exercise 15 — Improvement Heuristic:** after computing C, try dropping a vertex v if all edges remain covered. Prove the pruned cover remains valid, and since size only decreases, the 2-approx bound cannot worsen. Observe how results depend on removal order.

**Exercise 16 — Applications:** identify when a practical problem has unequal vertex weights, when it is bipartite, and when self-loops are allowed. Pick a solver matching the exact model.

## 27. Final Checklist

Before applying the algorithm:

- The problem is **unweighted vertex cover on an undirected loop-free graph**.
- A matching is a set of **vertex-disjoint** edges.
- Use a **maximal matching**, not necessarily a maximum matching.
- Scan every edge and select an edge when **both endpoints are unmatched**.
- Add **both endpoints** of every matching edge to C.
- Verify the cover by checking **every edge has at least one endpoint in C**.
- Remember the lower bound **|M|≤OPT** and output **|C|=2|M|**.
- Conclude **OPT≤|C|≤2 OPT**, including edgeless graphs in inequality form.
- Do not transfer the guarantee to weighted vertex cover by swapping vertex count for total weight.
- Main code runs in **O(n+m)** time; the 2^n oracle is solely for small-n testing.
- Verify validity, maximality, and approximation factor together, not size alone.

**Conclusion:** Taking the endpoints of a **maximal matching** is one of the clearest examples of an approximation algorithm with a **provable guarantee**, rather than a mere heuristic. Greedy builds the matching fast, maximality ensures all edges are covered, and vertex-disjointness yields a lower bound on OPT. Together, these three properties give the NP-hard general Vertex Cover problem a simple, reliable **O(n+m) 2-approximation** when applied within the proper data model.
