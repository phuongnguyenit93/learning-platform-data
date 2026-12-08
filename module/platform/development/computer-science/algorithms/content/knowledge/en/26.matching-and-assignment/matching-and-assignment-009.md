# General Graph Matching and the Blossom Contraction Idea

A **matching** in an undirected graph is a set of edges such that no two edges share an endpoint. The **maximum-cardinality matching** problem seeks a matching M maximizing the edge count `|M|`. **General** graphs may contain odd cycles and thus cannot necessarily be partitioned into two sides.

For bipartite graphs, **augmenting-path** algorithms such as Kuhn or Hopcroft–Karp work very efficiently. In general graphs, however, finding augmenting paths encounters a new obstacle: a **blossom**, namely an **odd alternating cycle** arising when two even branches in the same search tree meet. **Edmonds' blossom** algorithm handles this by **contracting** the blossom into a super-vertex, continuing the search on the contracted structure, and then **expanding (lifting)** the blossom to recover a valid augmenting path in the original graph.

Important: the algorithm in this lesson solves **unweighted maximum-cardinality matching** on **general undirected graphs**, not maximum-weight matching. Weighted blossom variants require a more complex dual/slack mechanism. This lesson presents the concepts, correctness basis, an example where blossom contraction is genuinely needed, Edmonds' procedure, a complete Java 17+ implementation, edge cases, and independent verification.

## 1. Matching, Maximal, Maximum, and Perfect

Given \(G=(V,E)\), where each edge connects two distinct vertices. A set \(M\subseteq E\) is a **matching** if no vertex belongs to more than one edge of M.

\[
\nu(G)=\max_{\text{matching }M\subseteq E}|M|
\]

is the **maximum matching size**. Each matched edge occupies two vertices, so:

\[
0\le \nu(G)\le\left\lfloor\frac{|V|}{2}\right\rfloor.
\]

| Concept | Definition |
|---|---|
| Matching | Set of pairwise vertex-disjoint edges |
| Maximal matching | Cannot **add a single edge** and remain a matching |
| Maximum matching | Matching with the **largest number of edges** over the whole graph |
| Perfect matching | All vertices matched; for n>0, n must be even |
| Free/unmatched vertex | Vertex not incident to any current matching edge |
| Mate/partner | Vertex matched to v, or `-1` if v is free |

**Maximal does not mean maximum.** On the four-vertex path:

~~~text
0 -- 1 -- 2 -- 3
~~~

Matching `M={(1,2)}` is maximal: neither `(0,1)` nor `(2,3)` can be added while keeping the existing edge. Yet matching `N={(0,1),(2,3)}` has two edges, which is better. An algorithm that merely matches greedily until no new edge can be added **does not guarantee maximum**.

A **perfect matching** is a special case of maximum matching with `n/2` edges when n is even. For odd n, a perfect matching is impossible because matched edges always cover an even number of vertices. Even graphs with even n may lack a perfect matching — for instance, a graph with an isolated vertex.

The graph need not be connected: a global matching is the union of matchings across components. A **self-loop** `u–u` cannot pair two distinct vertices and is ignored in implementation. **Parallel edges** between u and v may appear in input, yet cannot match u with v twice.

## 2. Alternating Paths and Augmenting Paths

Suppose we have a current matching M.

- A **matched edge** belongs to M.
- An **unmatched edge** does not belong to M.
- An **alternating path** alternates between matched and unmatched edges.
- An **augmenting path** is a **simple** alternating path whose two endpoints are free vertices, with both first and last edges unmatched.

An augmenting path has an odd number of edges, \(2t+1\). It contains \(t\) matched edges and \(t+1\) unmatched edges.

~~~text
Before: 0 -- 1 == 2 -- 3
After:  0 == 1 -- 2 == 3
~~~

The symbol `==` denotes a matched edge. We **flip the state** of every edge along the path: removing matched edges and adding previously unmatched edges.

Written via **symmetric difference**:

\[
M'=M\triangle E(P).
\]

After flipping augmenting path P, both free endpoints gain new mates; each internal vertex merely swaps one mate for another; every vertex still participates in at most one edge. Meanwhile:

\[
|M'|=|M|-t+(t+1)=\boxed{|M|+1}.
\]

This is the only operation that increases matching size in Edmonds' algorithm. **Contracting a blossom does not itself increase the edge count**; contraction only uncovers augmenting paths hidden by odd-cycle structure.

## 3. Berge's Lemma: Optimality Condition

**Berge's lemma** states:

\[
\boxed{M\text{ is a maximum matching}
\iff
\text{no augmenting path exists relative to }M.}
\]

**If an augmenting path exists**, flipping increases `|M|` by 1, so M is not maximum.

**If no augmenting path exists**, suppose a matching N exists with `|N|>|M|`. Consider the graph containing only edges in the **symmetric difference \(M\triangle N\)**. Because each vertex takes at most one edge from M and one from N, each component is an alternating path or alternating cycle. Since N has more edges than M, at least one path component has **one more N-edge than M-edge**. That path has both endpoints free in M, so it is an M-augmenting path — contradiction.

Therefore an algorithm can find a maximum matching via:

~~~text
M = empty matching
while exists an augmenting path P relative to M:
    M = M symmetric_difference edges(P)
return M
~~~

The remaining difficulty is **finding complete augmenting paths on graphs with odd cycles**.

## 4. Why Can Bipartite Augmenting-Path Search Fail?

In a **bipartite** graph \(V=L\cup R\), every edge connects L to R, and **no odd cycles exist**. An alternating search tree from a free vertex neatly separates **even/odd** positions by path edge count:

- At an **even position**, inspect unmatched edges to reach an odd position.
- If the odd position is matched, follow its matched edge to another even position.
- If the odd position is free, the path from the free root to it is an augmenting path.

In a general graph, an edge can connect **two even positions in the same alternating tree**. That edge, together with the two branches up to their common ancestor, forms an **odd cycle**. Skipping it because "both ends are already explored" can miss an augmenting path. Immediately calling it an augmenting path is also wrong: both branches may share **the same free root**, failing to yield two distinct free endpoints.

Edmonds identified this case as a **blossom** and **contracted it temporarily into a super-vertex**.

## 5. Blossoms and Blossom Bases

A **blossom** in the current search state is an **odd-length** cycle formed by alternating path segments together with an **edge joining two even positions**. The cycle has a **base** vertex, where the two branches of the alternating tree meet.

Cycles of 3, 5, 7,... edges can all be blossoms **if they satisfy the alternating invariant**. Do not arbitrarily contract **every odd cycle** in the graph: the proper condition depends on the **current matching** and the **alternating BFS tree**.

Properties:

- Around a blossom, matched and unmatched edges **alternate**, with a special meeting at the base due to odd cycle length.
- The base connects to the upper part of the alternating tree, or is itself the free root.
- When contracted, all vertices in the blossom act temporarily as one super-vertex B, while outgoing edges retain **original endpoint info** so the blossom can later be expanded.
- A blossom can lie inside a larger blossom (**nested blossoms**), so the implementation must handle already-contracted bases.

To understand the role of odd cycles, consider an example where one **actually lies on a needed augmenting path**, not just an isolated triangle.

## 6. Example Where Blossom Contraction Is Mandatory to Find One More Pair

A 6-vertex graph with undirected edges in order:

~~~text
(0,1), (0,3), (0,4), (0,5),
(1,2), (1,3),
(2,3), (2,4), (2,5)
~~~

Start with the empty matching and search for augmenting paths in vertex order `0..5` and input adjacency order. The first two passes yield:

\[
M=\{(0,1),(2,3)\}.
\]

Vertices 4 and 5 remain free. Keeping M fixed and trying to add a single edge between **two free vertices** fails because **no edge 4–5 exists**. Yet a perfect matching exists.

### Building the Alternating Tree from Free Root 4

Two reachable branches:

~~~text
4 -- 0 == 1
|
2 == 3
~~~

Here 4–0 and 4–2 are unmatched; 0–1 and 2–3 are matched. Hence **1 and 3 are two even positions** in the tree rooted at 4.

The graph has an **unmatched edge 1–3**. This edge closes the cycle:

\[
\boxed{4\to0\to1\to3\to2\to4.}
\]

Consecutive cycle edges have states:

~~~text
4-0: unmatched
0-1: matched
1-3: unmatched
3-2: matched
2-4: unmatched
~~~

This is a **5-edge blossom** with base **4**. The odd cycle appears when connecting the two even positions 1 and 3. Contract the five vertices in the cycle into one super-vertex B.

### Finding an Augmenting Path in the Contracted Graph

Edge `0–5` exists in the original graph, so after contracting the blossom, an edge remains from B to free vertex 5. In the contracted representation, augmenting path **B–5** is found.

However, the final result must be a **valid path in the original graph**, not `B–5` with a virtual vertex. Expanding the blossom in the proper alternating direction yields:

~~~text
4 -- 2 == 3 -- 1 == 0 -- 5
~~~

Augmenting path:

\[
\boxed{4\to2\to3\to1\to0\to5}
\]

with 5 edges: *unmatched, matched, unmatched, matched, unmatched*. Both ends 4 and 5 are free. Flipping yields:

\[
\boxed{M'=\{(0,5),(1,3),(2,4)\}.}
\]

Matching `M'` has **3 pairs on 6 vertices**, which is **perfect** and therefore **maximum**.

This highlights the difference between **contracting to search** and **actual matching**: contraction does not erase original vertices, and flipping after expanding the blossom replaces `(0,1),(2,3)` with three new pairs `(0,5),(1,3),(2,4)`.

### Checking via Berge's Lemma

After the third augmentation, every vertex is matched, so no two free endpoints remain for another augmenting path. By Berge, the matching is maximum. On this graph the general bound \(\lfloor6/2\rfloor=3\) is also achieved.

A naive search that **ignores all even–even edges** in the same tree gets stuck at 2 pairs on this exact input order; Edmonds' algorithm obtains 3 pairs by contracting and expanding the blossom.

## 7. Why Does Contracting a Blossom Never Lose Augmenting Paths?

This is Edmonds' key proof insight.

A valid blossom is an odd alternating cycle with a **base**. When an augmenting path in the contracted graph enters super-vertex B and exits via another edge, we must connect the entry and exit points through a **segment of the blossom cycle** so the resulting sequence remains **alternating** and repeats no vertex.

Because the cycle has an **odd number of vertices**, there are two ways around the cycle from any position to the base. Given the matching configuration on the blossom, we can choose the direction with the **matching parity** needed to flip the augmenting path without violating matching constraints.

The **blossom contraction theorem** states: for a valid blossom, contraction preserves **whether an augmenting path exists** in a way that allows **lifting/expanding** any discovered augmenting path back to the original graph. Contraction is sound because it never drops a needed augmenting-path witness.

**Do not confuse:** an arbitrary odd cycle might not carry the right matching structure; contracting the wrong cycle offers no guarantee of recovering a valid augmenting path.

### Nested Blossoms

After one contraction, another edge may form a blossom **enclosing a previously contracted blossom**. Array-based implementations use `base[v]` for the representative base of v's contracted component and update `parent`, `used` to reflect the post-contraction alternating state.

Many expositions implement contraction by physically building a new graph and saving structures to expand later. The Java code here uses **implicit contraction via `base` arrays**, avoiding graph rebuilding at each step; augmenting paths are lifted through `parent` links **adjusted during contraction**.

## 8. State Arrays in Edmonds' Algorithm

Consider the classic Edmonds BFS implementation searching for an augmenting path from **one free root**:

| Array/Field | Meaning |
|---|---|
| `mate[v]` | Partner of v, or `-1` if free; stores global matching |
| `parent[v]` | Alternating predecessor on search path, updated during contraction |
| `base[v]` | Representative base of the blossom currently containing v |
| `used[v]` | Whether v has been visited/enqueued as an **even position** |
| `inBlossom[v]` | Marks bases on the newly discovered blossom |
| `queue` | Even positions awaiting expansion |
| `root` | Free root of a single augmenting-path search |

**Do not confuse `used` with "every seen vertex".** An odd vertex is an intermediate step entered via an unmatched edge and exited via a matched edge; typically **the odd vertex's mate** is enqueued as a new even position.

### Handling an Edge `v–u` When `v` Is at an Even Position

1. If `base[v] == base[u]`, the edge is **internal to an already contracted blossom** → skip.
2. If `mate[v] == u`, edge `v–u` is **v's current matching edge** → do not take it as the next unmatched step.
3. If u is **`root`**, or u is an **even position already in the alternating tree**, edge `v–u` closes a blossom; find the **LCA of the two branches in the alternating tree**, mark, and contract.
4. If u has no `parent[u]` yet, set `parent[u]=v`. If u is **free**, an augmenting path is found; if u is **matched**, enqueue `mate[u]` as an even position.
5. Remaining cases are edges that do not extend states under the rules above.

A typical condition to recognize case (3) in this array representation is:

~~~text
u == root
OR (mate[u] != -1 AND parent[mate[u]] != -1)
~~~

This condition holds only for the **exact `parent/mate/used` invariants** of the algorithm below. Do not take a different BFS algorithm and replace "u visited" with this check without re-proving even/odd state invariants.

## 9. Finding the Base via LCA in the Alternating Tree

Finding LCA here means finding the **meeting point of two branches in the alternating search tree**, **not** LCA on a fixed rooted tree of the input graph.

Given two even positions x, y. From each side, walk backward along the chain:

~~~text
a = base[a]
mark base a
if mate[a] == -1: reached free root
else: a = parent[mate[a]]
~~~

The step `parent[mate[a]]` moves back **two alternating-path edges**: across a matched edge to `mate`, then across the alternating parent edge to a higher even position.

First mark every base on the path from x to the root, then trace back from y until hitting a marked base. That meeting base is the **new blossom base**.

### Marking and Contracting

Given new base b:

- Walk from x to b and from y to b, marking bases along both branches.
- Adjust `parent` where needed so an augmenting path can **pass through the blossom and expand later**.
- For every vertex i whose base was marked, set `base[i]=b`.
- If any position newly becomes **even and expandable**, enqueue it.

The current matching `mate` **does not change** during contraction. Only when another free endpoint is reached does the algorithm trace `parent` and `mate` backward to flip the matching.

LCA/marking must handle **inner contracted blossoms** carefully; `base` represents the entire contracted set, not just one physical vertex.

## 10. Full Algorithm and Invariants

Initialize all `mate[v]=-1`, then test each free vertex as a BFS root:

~~~text
EDMONDS_MAXIMUM_MATCHING(G):
    mate[all vertices] = -1

    for root in vertices:
        if mate[root] != -1:
            continue

        used[:] = false
        parent[:] = -1
        base[v] = v for all v

        queue = [root]
        used[root] = true

        while queue not empty:
            v = popFront(queue)
            for each neighbor u of v:
                if base[v] == base[u] or mate[v] == u:
                    continue

                if v--u closes an alternating odd blossom:
                    b = LCA_BASE(v,u)
                    markPath(v,b,u)
                    markPath(u,b,v)
                    contract bases to b
                    enqueue newly even vertices

                else if parent[u] == -1:
                    parent[u] = v

                    if mate[u] == -1:
                        FLIP_AUGMENTING_PATH_FROM(u)
                        stop this BFS successfully
                    else:
                        enqueue mate[u] as an even position

    return mate
~~~

**Matching invariant:** each v has at most one mate, and if `mate[v]=u`, then `mate[u]=v`.

**Search invariant:** `queue` contains even positions reachable by alternating paths from `root`, modulo contracted blossoms. `parent` and `base` are maintained so any discovered augmenting path can be lifted back to the original graph.

**Augment invariant:** tracing back from the new free endpoint to `root` flips matched/unmatched edges along an augmenting path, increasing pair count by exactly 1.

**Termination:** when no augmenting path exists for any remaining free root, by Berge the matching is maximum. A BFS from one root may fail even while the matching is not yet optimal at other roots; hence all remaining free roots must still be tried.

### Single Root vs. Multi-Root?

There is a variant searching via a **multi-source BFS forest** from multiple free vertices: when two trees from **different roots** meet, an augmenting path connecting both roots is found; when two even positions from the **same root** meet, a blossom arises.

The Java code below uses **single-root BFS** for each free vertex, making blossom detection and maintaining one alternating tree clearer. Do not mix multi-root tree-meeting logic into single-root code without adjusting invariants.

## 11. Java 17+: Edmonds' Blossom for Maximum-Cardinality Matching

The code below is a complete program **`GeneralMatchingBlossomDemo.java`**:

- **Undirected** graph, vertices `0..n-1`.
- Supports **odd cycles**, disconnected graphs, isolated vertices.
- Ignores self-loops; allows parallel edges (though deduplicating can optimize).
- Uses `mate=-1` for unmatched vertices.
- Runs BFS from each free root; on blossom, finds **LCA base**, runs `markPath`, updates `base`s and `queue`.
- When another free vertex is reached, `flipAugmentingPath` flips matched pairs using updated `parent/mate`.
- `blossomEvents` merely observes **how many contraction events occurred during search**, not the number of odd cycles in the graph.
- Prints pair list ordered by smaller endpoint ID for verification.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class GeneralMatchingBlossomDemo {
    record Edge(int u, int v) {}

    record MatchingResult(
        int cardinality, int[] mate, int blossomEvents
    ) {
        List<String> pairs() {
            List<String> result = new ArrayList<>();
            for (int u = 0; u < mate.length; u++) {
                if (mate[u] > u) {
                    result.add(u + "-" + mate[u]);
                }
            }
            return List.copyOf(result);
        }

        int unmatchedVertices() {
            int result = 0;
            for (int partner : mate) {
                if (partner == -1) {
                    result++;
                }
            }
            return result;
        }

        boolean isPerfect() {
            return unmatchedVertices() == 0;
        }
    }

    static final class Matcher {
        final int n;
        final List<List<Integer>> graph;
        final int[] mate;
        final int[] parent;
        final int[] base;
        final boolean[] used;
        final boolean[] inBlossom;
        int blossomEvents = 0;

        Matcher(int n, List<Edge> edges) {
            Objects.requireNonNull(edges, "edges");
            if (n < 0) {
                throw new IllegalArgumentException(
                    "negative number of vertices"
                );
            }
            this.n = n;
            graph = new ArrayList<>();
            for (int v = 0; v < n; v++) {
                graph.add(new ArrayList<>());
            }

            for (Edge edge : edges) {
                if (edge == null || edge.u() < 0 || edge.u() >= n
                        || edge.v() < 0 || edge.v() >= n) {
                    throw new IllegalArgumentException(
                        "invalid edge endpoint"
                    );
                }
                if (edge.u() == edge.v()) {
                    continue; // Self-loop cannot match two vertices.
                }
                graph.get(edge.u()).add(edge.v());
                graph.get(edge.v()).add(edge.u());
            }

            mate = new int[n];
            parent = new int[n];
            base = new int[n];
            used = new boolean[n];
            inBlossom = new boolean[n];
            Arrays.fill(mate, -1);
        }

        // Lowest common base of two even search positions.
        private int lcaBase(int a, int b) {
            boolean[] seen = new boolean[n];

            while (true) {
                a = base[a];
                seen[a] = true;
                if (mate[a] == -1) {
                    break;
                }
                a = parent[mate[a]];
            }

            while (true) {
                b = base[b];
                if (seen[b]) {
                    return b;
                }
                b = parent[mate[b]];
            }
        }

        // Mark two alternating branches up to blossomBase.
        private void markPath(int v, int blossomBase, int child) {
            while (base[v] != blossomBase) {
                inBlossom[base[v]] = true;
                inBlossom[base[mate[v]]] = true;
                parent[v] = child;
                child = mate[v];
                v = parent[mate[v]];
            }
        }

        private void flipAugmentingPath(int endpoint) {
            int v = endpoint;
            while (v != -1) {
                int p = parent[v];
                int next = p == -1 ? -1 : mate[p];
                mate[v] = p;
                if (p != -1) {
                    mate[p] = v;
                }
                v = next;
            }
        }

        // BFS one alternating tree from an unmatched root.
        private boolean findAugmentingPath(int root) {
            Arrays.fill(used, false);
            Arrays.fill(parent, -1);
            for (int v = 0; v < n; v++) {
                base[v] = v;
            }

            ArrayDeque<Integer> queue = new ArrayDeque<>();
            used[root] = true;
            queue.add(root);

            while (!queue.isEmpty()) {
                int v = queue.remove();

                for (int u : graph.get(v)) {
                    // Ignore internal and currently matched edges.
                    if (base[v] == base[u] || mate[v] == u) {
                        continue;
                    }

                    // Even-even edge within this search tree.
                    if (u == root
                            || (mate[u] != -1
                                && parent[mate[u]] != -1)) {
                        int b = lcaBase(v, u);
                        Arrays.fill(inBlossom, false);
                        markPath(v, b, u);
                        markPath(u, b, v);
                        blossomEvents++;

                        for (int i = 0; i < n; i++) {
                            if (inBlossom[base[i]]) {
                                base[i] = b;
                                if (!used[i]) {
                                    used[i] = true;
                                    queue.add(i);
                                }
                            }
                        }
                    } else if (parent[u] == -1) {
                        parent[u] = v;

                        if (mate[u] == -1) {
                            flipAugmentingPath(u);
                            return true;
                        }

                        int w = mate[u];
                        used[w] = true;
                        queue.add(w);
                    }
                }
            }
            return false;
        }

        MatchingResult solve() {
            for (int root = 0; root < n; root++) {
                if (mate[root] == -1) {
                    findAugmentingPath(root);
                }
            }

            int cardinality = 0;
            for (int u = 0; u < n; u++) {
                if (mate[u] > u) {
                    cardinality++;
                }
            }
            return new MatchingResult(
                cardinality, mate.clone(), blossomEvents
            );
        }
    }

    static MatchingResult maximumMatching(
        int vertices, List<Edge> edges
    ) {
        return new Matcher(vertices, edges).solve();
    }

    static void printResult(String label, MatchingResult result) {
        System.out.println(label + ": size="
            + result.cardinality()
            + ", pairs=" + result.pairs()
            + ", unmatched=" + result.unmatchedVertices()
            + ", blossomEvents=" + result.blossomEvents());
    }

    public static void main(String[] args) {
        List<Edge> needsBlossom = List.of(
            new Edge(0, 1), new Edge(0, 3),
            new Edge(0, 4), new Edge(0, 5),
            new Edge(1, 2), new Edge(1, 3),
            new Edge(2, 3), new Edge(2, 4),
            new Edge(2, 5)
        );
        MatchingResult example =
            maximumMatching(6, needsBlossom);
        printResult("Blossom example", example);
        System.out.println("Blossom example perfect: "
            + example.isPerfect());

        MatchingResult triangle = maximumMatching(3, List.of(
            new Edge(0, 1),
            new Edge(1, 2),
            new Edge(2, 0)
        ));
        printResult("Triangle", triangle);

        MatchingResult fiveCycle = maximumMatching(5, List.of(
            new Edge(0, 1),
            new Edge(1, 2),
            new Edge(2, 3),
            new Edge(3, 4),
            new Edge(4, 0)
        ));
        printResult("Five-cycle", fiveCycle);

        MatchingResult bipartite = maximumMatching(6, List.of(
            new Edge(0, 3), new Edge(0, 4),
            new Edge(1, 3), new Edge(1, 5),
            new Edge(2, 4)
        ));
        printResult("Bipartite", bipartite);

        MatchingResult parallelLoops = maximumMatching(3, List.of(
            new Edge(0, 0),  // ignored self-loop
            new Edge(0, 1),
            new Edge(0, 1),  // parallel edge
            new Edge(1, 2)
        ));
        printResult("Parallel and loops", parallelLoops);

        MatchingResult isolated = maximumMatching(4, List.of());
        printResult("Four isolated", isolated);

        MatchingResult empty = maximumMatching(0, List.of());
        printResult("Empty graph", empty);

        try {
            maximumMatching(2, List.of(new Edge(0, 2)));
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid edge rejected: "
                + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac GeneralMatchingBlossomDemo.java
java GeneralMatchingBlossomDemo
~~~

**Exact stdout with the sample data and exploration order above:**

~~~text
Blossom example: size=3, pairs=[0-5, 1-3, 2-4], unmatched=0, blossomEvents=1
Blossom example perfect: true
Triangle: size=1, pairs=[0-1], unmatched=1, blossomEvents=1
Five-cycle: size=2, pairs=[0-1, 2-3], unmatched=1, blossomEvents=1
Bipartite: size=3, pairs=[0-3, 1-5, 2-4], unmatched=0, blossomEvents=0
Parallel and loops: size=1, pairs=[0-1], unmatched=1, blossomEvents=0
Four isolated: size=0, pairs=[], unmatched=4, blossomEvents=0
Empty graph: size=0, pairs=[], unmatched=0, blossomEvents=0
Invalid edge rejected: invalid edge endpoint
~~~

### Explanation of Key Code Sections

**Graph data:** each undirected edge is added to both endpoints' adjacency lists. Self-loops are skipped; parallel edges are still scanned, yet matching pairs **vertices**, not edge copy counts.

**Augmenting-path search:** `findAugmentingPath(root)` starts from a free vertex and runs BFS over even positions. Matched odd vertices lead to their mates, enqueueing the next even position.

**Blossom detection:** when `u==root` or u is an even position already in the tree per the `parent/mate` invariant, the algorithm computes `lcaBase(v,u)`. It marks both branches via `markPath`, adjusts `parent` to allow blossom expansion, assigns the shared base, and enqueues newly even positions.

**Flipping the matching:** upon meeting a free vertex at the end of an alternating path, `flipAugmentingPath` traces `parent` and `mate` backward. It saves `next` **before** updating `mate`; mutating `mate` too early would lose the path back to `root`.

**Matching copy:** `result` returns `mate.clone()`. A Java record still exposes an array mutable via its accessor, so a real library wanting full immutability should perform a defensive copy on read. The demo only prints `result`.

**Do not use `blossomEvents` as a correctness criterion:** a graph may contain a triangle yet a search encounters no blossom because an augmenting path finishes early. Other graphs contract multiple times in one or several BFS passes. Only **cardinality and validity** determine matching quality.

## 12. Proof of Algorithm Correctness

There are three proof layers.

**Layer 1 — Valid matching after every augmentation.** Initially the matching is empty. An augmenting path is a simple alternating path with two free endpoints. Flipping edges on it keeps every vertex with at most one mate and increases cardinality by exactly one.

**Layer 2 — Search misses no augmenting path.** Searching for augmenting paths in bipartite graphs relies on even/odd alternating trees. For general graphs, Edmonds handles edges between two even positions via **valid blossom contraction**. The blossom contraction theorem preserves augmenting-path existence; `base/parent` info enables lifting/expanding any found path back to original vertices. Thus a complete search from a free root finds an augmenting path whenever one exists from that root under the current matching.

**Layer 3 — Proper termination.** If no augmentation is possible from any free vertex, no augmenting path exists. By Berge, the current matching is maximum. The number of augmentations cannot exceed \(\lfloor n/2\rfloor\), as each adds exactly one edge.

In the six-vertex example, after two augmentations, the third **cannot** be found by merely "adding one new edge". Contracting the 5-vertex cycle with base 4 constructs augmenting path `4–2–3–1–0–5`; flipping gives a valid 3-pair matching.

## 13. Complexity and Algorithm Selection

For a **simple** graph with n vertices, m edges, basic BFS-based Edmonds blossom has the standard bound:

\[
\boxed{O(n^3)\text{ time},\qquad O(n+m)\text{ space}.}
\]

Each search scans edges, updates `base` states, finds LCA, and contracts blossoms. The outer loop runs at most O(n) root searches; array passes for blossom handling take O(n) per operation. Arrays `mate/parent/base/used/inBlossom` take O(n), adjacency lists take O(n+m).

**Graphs with many parallel edges:** the code keeps duplicates in adjacency lists, so scan cost depends on actual m. The `O(n³)` bound is usually stated for simple graphs or after **deduplicating endpoint pairs** (when only maximizing pair count). For multigraphs, account for m; a conservative bound can be written `O(nm+n³)` for a straightforward implementation.

Comparison:

| Problem | Algorithm | Typical Bound |
|---|---|---|
| Cardinality matching on bipartite graphs | Kuhn DFS | `O(VE)` |
| Cardinality matching on bipartite graphs | Hopcroft–Karp | `O(E√V)` |
| Cardinality matching on general undirected graphs | Classic Edmonds blossom | `O(V³)` |
| Bipartite min-cost assignment | Hungarian | `O(n³)` on square cost table |
| General maximum-weight matching | Weighted blossom / specialized algorithm | Not the unweighted code in this lesson |

If the graph is known to be bipartite, Hopcroft–Karp is usually preferable. If the graph has odd cycles, simple augmenting paths without blossom handling **are no longer complete**.

**Kőnig's theorem** — maximum matching size equals minimum vertex cover size — holds only for **bipartite** graphs. On a triangle, `maximum matching size=1` yet `minimum vertex cover size=2`; do not use that equality to verify matchings on general graphs.

## 14. Edge Cases and Common Mistakes

| Case | Correct Handling |
|---|---|
| `n=0` | Empty matching, size 0; vacuously every vertex is matched |
| `n=1` no edges | Size 0; one free vertex |
| Single edge `0–1` | Size 1 |
| Triangle | Size 1, cannot be perfect |
| 5-vertex odd cycle | Size 2 |
| 6-vertex even cycle | Can be perfect, size 3 |
| n-vertex clique | Size \(\lfloor n/2\rfloor\) |
| Isolated vertex | Keeps `mate=-1` |
| Multi-component graph | Matches independently per component |
| Self-loop | Ignored, not a valid pair |
| Parallel edges | Do not create two pairs between the same two vertices |
| Weighted graph | If maximizing total weight, a different algorithm is needed |
| Multiple optimal matchings | Can return any valid matching of maximum size |
| ID outside `0..n-1` | Reject input |
| Odd n | Cannot have a perfect matching |

**Important implementation traps:**

1. Confusing **maximal** with **maximum**.
2. Not searching for augmenting paths, matching only greedily.
3. Using a bipartite algorithm on a general graph containing odd cycles.
4. Skipping all even–even edges in the alternating tree.
5. Treating a same-root even–even edge directly as an augmenting path.
6. Contracting an odd cycle **lacking the alternating structure** of the current matching.
7. Picking the smallest ID as base instead of **the search-tree base**.
8. Finding LCA on the original graph instead of the alternating BFS tree.
9. Failing to maintain `base` consistently with nested blossoms.
10. Forgetting to adjust `parent` on contraction, breaking blossom expansion.
11. Setting `used=true` for every seen vertex without distinguishing even/odd positions.
12. Forgetting to reset `used/parent/base` before a new augmenting-path search.
13. Also resetting `mate` after each BFS, erasing the built matching.
14. Updating only one side `mate[u]=v`, forgetting `mate[v]=u`.
15. Flipping an augmenting path without saving the old mate before mutating.
16. Failing to skip the current matching edge when inspecting unmatched steps from an even vertex.
17. Forgetting to check self-loops or add undirected edges in both directions.
18. Forcing a matching to be perfect when the graph does not permit one.
19. Demanding two programs return **the exact same pairs** when multiple optima exist.
20. Using blossom-contraction counts as an optimality metric, when only **augment** increases size.
21. Thinking Hopcroft–Karp `O(E√V)` works on graphs with triangles.
22. Using **unweighted** blossom for maximizing total weight.
23. Applying Kőnig's matching–vertex-cover equality to general graphs.
24. Not cross-checking against an independent oracle on small graphs with multiple blossoms.
25. Forgetting pair count is always `≤floor(n/2)`.
26. Failing to verify `mate[mate[u]]==u` on all matched vertices.

## 15. Independent Testing via Bitmask DP

Because Edmonds' blossom contraction has many interacting states, testing only on triangles or bipartite graphs is insufficient. For small n (typically `n≤16–20` depending on memory), build a **memoized bitmask brute-force oracle**, completely independent of BFS/blossom.

Let `opt(S)` be the maximum number of matched pairs among vertices remaining in set S. Pick the lowest vertex u in S:

- **Leave u unmatched:** value `opt(S\{u})`.
- **Match u with an adjacent v in S:** value `1+opt(S\{u,v})`.

Take the maximum:

\[
opt(S)=\max\left(
opt(S\setminus\{u\}),
\max_{\substack{v\in S\setminus\{u\}\\\{u,v\}\in E}}
[1+opt(S\setminus\{u,v\})]
\right).
\]

For empty S, `opt(0)=0`. This oracle has exponential cost, yet is ideal for verifying **optimal size** across hundreds of small random graphs.

When testing the returned matching:

1. `mate[u]` equals `-1` or a valid ID other than u.
2. If `mate[u]=v`, then `mate[v]=u` must hold.
3. Pair `(u,v)` must be a real edge in the graph.
4. No vertex appears in more than one pair.
5. `cardinality` equals the exact pair count.
6. `unmatched=n-2*cardinality`.
7. `cardinality==opt(V)` from the oracle on small graphs.
8. Shuffle edge order: specific pairings may change, yet optimal size stays unchanged.
9. Test graphs with triangles, 5-cycles, bipartite graphs, parallel edges, self-loops, isolated vertices, and nested blossoms.

An oracle is better than comparing against a single sample matching: on graphs with multiple maximum matchings, specific pairs can differ while size remains optimal.

## 16. Practice Questions

**Exercise 1.** On path `0–1–2–3`, is matching `{(1,2)}` maximal or maximum?

*Answer:* **Maximal but not maximum**. `{(0,1),(2,3)}` has 2 edges.

**Exercise 2.** By how many pairs does a 7-edge augmenting path increase the matching?

*Answer:* **One**. It has four unmatched edges and three matched edges.

**Exercise 3.** Does having no direct edge between two free vertices prove a matching is maximum?

*Answer:* **Not yet**. An augmenting path can have length 3, 5,... edges passing through existing matched pairs.

**Exercise 4.** When is a matching maximum according to Berge?

*Answer:* When **no augmenting path exists** relative to the current matching.

**Exercise 5.** How many edges does a maximum matching on a triangle have?

*Answer:* **1**, because a triangle has only three vertices.

**Exercise 6.** How many edges does a maximum matching on a 5-vertex cycle have?

*Answer:* **2**, leaving one vertex free.

**Exercise 7.** In the six-vertex graph of the lesson, after `M={(0,1),(2,3)}`, what free root is used to search for another augmenting path?

*Answer:* **4**. The other free vertex is **5**.

**Exercise 8.** What cycle is the odd blossom appearing when inspecting edge `1–3` on the alternating tree rooted at 4?

*Answer:* **`4–0–1–3–2–4`**, consisting of five alternating edges; base is **4**.

**Exercise 9.** What is an augmenting path from 4 to 5 in the example?

*Answer:* **`4–2–3–1–0–5`**, flipping to `{(2,4),(1,3),(0,5)}`.

**Exercise 10.** When contracting a blossom, has the matching size increased yet?

*Answer:* **Not yet**. Contraction only changes the search representation; flipping an **augmenting path** increases size.

**Exercise 11.** Of which tree is the LCA used to find the blossom base?

*Answer:* The **current alternating BFS tree**, accounting for already-contracted bases, not an arbitrary rooted tree of the graph.

**Exercise 12.** Why doesn't Hopcroft–Karp need blossom contraction?

*Answer:* Because bipartite graphs **have no odd cycles**.

**Exercise 13.** A graph has one triangle, one independent edge, and two isolated vertices. How many edges in a maximum matching?

*Answer:* **2**, one edge from the triangle and the independent edge.

**Exercise 14.** Can a 9-vertex graph have 5 matched edges?

*Answer:* **No**. Each edge uses two vertices, so at most `floor(9/2)=4`.

**Exercise 15.** Do two parallel edges `0–1` give two different matched pairs simultaneously?

*Answer:* **No**, both share the same two vertices.

**Exercise 16.** Is a self-loop `2–2` a matching edge in the sense of pairing two distinct vertices?

*Answer:* **No**, the code ignores self-loops.

**Exercise 17.** Does unweighted Edmonds blossom optimize total matching weight?

*Answer:* **Not guaranteed**. It only maximizes **edge count**; weighted problems need a separate algorithm.

**Exercise 18.** How do you independently verify optimality on graphs with very small n?

*Answer:** **Bitmask DP / brute force**, trying leaving a vertex unmatched or matching it with a remaining neighbor, and taking the max.

**Summary:** Maximum matching on **general undirected graphs** rests on **Berge's lemma** and finding **augmenting paths**. Odd alternating cycles (**blossoms**) arise when even branches of one search tree meet; plain bipartite BFS can miss augmenting paths. Edmonds finds the **base**, **contracts the blossom**, continues searching, and **expands** the augmenting path back onto original vertices to flip the matching. The Java 17 implementation illustrates a 3-edge perfect matching enabled by one blossom contraction, supporting disconnected graphs, triangles, odd cycles, self-loops, and parallel edges. On simple graphs, the classic version typically has an **`O(V³)`** bound.
