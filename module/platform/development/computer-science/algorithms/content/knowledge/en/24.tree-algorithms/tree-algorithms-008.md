# Finding Tree Diameter with Appropriate Weight Assumptions

## 1. Frame the Problem Properly Before Choosing an Algorithm

**Tree diameter** is the maximum path length between two vertices in an **undirected tree**. A tree has n vertices, n−1 edges, is connected, and is acyclic; therefore between every pair of vertices u,v there is **a unique simple path**.

Three problem variants appear frequently and must not be conflated:

1. **Unweighted tree:** path length is the **number of edges**; every edge can be treated as weight 1. Use **two-sweep BFS/DFS** to find the diameter in O(n).
2. **Tree with nonnegative weights:** path length is the **sum of edge weights**, with all w≥0. Use **two tree traversals** (DFS or BFS-style parent-building with weight accumulation), taking a maximum-distance vertex after each sweep; this remains valid in O(n).
3. **Tree with negative edges:** path sums can be negative. The **two-sweeps farthest-vertex algorithm is no longer guaranteed correct**, even though each DFS still computes unique-path sums accurately. Use **tree dynamic programming (tree DP)** to find the maximum-sum path.

You must also clarify: can the optimal path have **0 edges**, or must it connect **two distinct vertices**? When negative weights exist, those two conventions can yield different answers.

This lesson moves from definitions and assumptions to proving two sweeps for w≥0, showing a counterexample when w<0, and presenting a standalone Java 17 program implementing both **nonnegative two-sweeps** and **signed-weight tree DP**, complete with tests and path reconstruction.

## 2. Definitions, Units, and Two Conventions

Given a tree \(T=(V,E)\) with n≥1, each undirected edge e carries an integer weight \(w(e)\). Because there is a unique simple path \(P(u,v)\), define:

\[
d(u,v)=\sum_{e\in P(u,v)} w(e).
\]

An unweighted tree is the case w(e)=1. If all w≥0 then d(u,v) is nonnegative; if some w<0 then d is not necessarily a “distance” in the metric sense, though the weight sum is still well-defined.

**Convention allowing identical endpoints (0-edge paths):**

\[
D_0=\max_{u,v\in V}d(u,v).
\]

Path u→u has sum 0, so D_0≥0. For n=1, D_0=0 with path `[0]`.

**Convention requiring distinct endpoints (at least one edge):**

\[
D_1=\max_{\substack{u,v\in V\\u\ne v}}d(u,v).
\]

D_1 is defined only when **n≥2**. It can be **negative**: in a tree consisting only of edge `0--1` with weight −5, `D_1=−5`, whereas `D_0=0`.

When n≥2 and all weights are nonnegative, D_0 and D_1 have **the same value**. The two-sweep program chooses **two distinct endpoints** whenever n≥2, even if all weights are 0. When n=1, it returns path `[0]` with value 0.

**Structural assumption:** The input must genuinely be a tree; a graph with n−1 edges is **not guaranteed** to be a tree if one component has a cycle and another vertex is isolated. The program uses DSU to verify structure and reject invalid graphs.

## 3. Key Insight: Computing Distances vs. Choosing Diameter

Suppose we pick a root vertex s. Because a tree has no cycles, the path from s to v is unique. Running DFS or BFS while recording parents computes:

\[
dist[s]=0,\qquad
dist[v]=dist[parent[v]]+w(parent[v],v).
\]

This formula is valid on a tree **even with negative weights**, because there are never multiple competing paths to choose among.

However, the rule:

> Pick a farthest vertex a from s, then pick a farthest vertex b from a, and a–b is the diameter

**is only generally guaranteed when weights are nonnegative**. Correctness of one sweep's weight sums **does not imply** correctness of picking endpoints greedily when negative edges exist.

In a general graph with cycles, DFS over a spanning tree only sums lengths along **DFS tree edges**, which need not be shortest paths. Therefore you cannot port the tree diameter algorithm directly to general graphs.

### Do We Need Dijkstra on a Tree with Nonnegative Weights?

**No.** Dijkstra uses a min-heap to select shortest paths in graphs with potentially many alternative routes. In a tree, every pair of vertices has **only one** simple path; accumulating weights along parent–child edges in O(n) gives exact `d(s,v)` without a `PriorityQueue`.

For an **unweighted** tree, BFS incrementing by 1 per edge works. For a weighted tree, regardless of whether a FIFO queue or DFS stack is used to traverse, **never assume the last vertex popped from the queue has the largest weight sum**; scan all `dist` values after traversal finishes.

## 4. Two Traversals for Unweighted Trees

When every edge has length 1:

~~~text
diameterUnweighted(tree):
    start = 0
    first = BFS(tree, start)           // dist = edge count
    a = a farthest vertex from start

    second = BFS(tree, a)
    b = a farthest vertex from a

    return second.dist[b],
           path a -> b reconstructed from second.parent
~~~

Why two sweeps? Because the first sweep only finds **one endpoint a**; the second sweep finds the opposite endpoint b and the length. No all-pairs search is needed.

Path example:

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5
~~~

BFS from 0 picks `a=5` (5 edges away). BFS from 5 picks `b=0` (5 edges away). The diameter in **edge count** is 5.

If a problem asks for the number of **vertices** on the diameter, this path has **6 vertices**, whereas the edge-count length is 5. Always state the unit clearly when printing results.

**Caution:** Two-sweep BFS for diameter **fails on arbitrary graphs with cycles**. The farthest-vertex endpoint property used here is a theorem specific to **trees**.

## 5. Two Traversals for Nonnegative-Weight Trees

When edge weights are nonnegative, simply replace adding 1 with the actual edge weight:

~~~text
twoSweepsNonnegative(tree):
    validate(tree)
    assert every edge weight >= 0

    first = traverseUniqueTreePaths(tree, 0)
    a = argmax_v first.distance[v]

    second = traverseUniqueTreePaths(tree, a)
    b = argmax_v second.distance[v]

    return length=second.distance[b],
           endpoints=(a,b),
           path=reconstruct(second.parent, b)
~~~

`traverseUniqueTreePaths` **needs no `PriorityQueue`**: every vertex has a unique path from the source, so one DFS/stack traversal computes all sums.

**Tie-breaking policy of the program:**
- When multiple candidates tie for maximum distance, choose the **smallest vertex ID**.
- When n≥2, exclude the traversal's own source from being chosen as the farthest vertex so the result has **two distinct endpoints**.
- When n=1, only vertex 0 exists, so `from=to=0` with length 0 is allowed.
- Returned endpoints need not be unique; the **diameter length** is still exact.

**Zero weights are allowed.** For example, `0--(0)--1--(0)--2` has diameter 0. The program picks `a=1` from source 0, then `b=0` from `a=1`; path `[1,0]` has sum 0, valid under the distinct-endpoints convention.

### Correctness of the `parent` Array

The second sweep starts at a. When discovering v from u across edge `(u,v)`, it sets `parent[v]=u`. Walking backward along `parent` from b to a and reversing gives path `a→b`, the unique simple path in the tree. **Never use the first sweep's `parent` array** to reconstruct `a→b`, because that array was built from a different source s.

## 6. Why Two Sweeps Are Correct When All Weights Are Nonnegative

A standard theorem for nonnegative-weight trees:

**A farthest vertex a from any starting vertex s is always an endpoint of at least one diameter; consequently, a farthest vertex b from a gives `d(a,b)=D`.**

This can be seen from tree path structure. Fix a diameter `p–q`. The path from s to the `p–q` spine meets the spine at a unique vertex. Any branch off the spine can be compared against the two directions toward p or q. If a branch were long enough to form a path longer than `p–q`, `p–q` would not be a diameter, a contradiction. The **nonnegative edge-length** assumption guarantees that extending along path segments never decreases total length during these comparisons. This implies a farthest vertex from s lies at an endpoint of some diameter.

Because a is an endpoint of a diameter, there exists q with `d(a,q)=D`. The second sweep chooses b farthest from a, so:

\[
d(a,b)\ge d(a,q)=D.
\]

Conversely, D is the maximum over all pairs, so `d(a,b)≤D`. Therefore:

\[
\boxed{d(a,b)=D}.
\]

This is the proof for two sweeps, **not** an assumption that “the deepest DFS vertex is automatically optimal” for arbitrary weights.

### Zero Weights and Multiple Diameters

When zero-weight edges exist, multiple pairs can achieve the same sum D. The theorem still applies because weights are **nonnegative**. The specific `(a,b)` chosen depends on the starting vertex and tie-breaking; simply verify the returned path has sum D.

If a problem asks to **list all diameter endpoint pairs** or pick the globally lexicographically smallest pair, two sweeps with local tie-breaking return only **one** pair; additional methods are needed for stronger selection rules.

## 7. Complete Example: 9-Vertex Tree with a Zero-Weight Edge

Undirected edges:

| Edge | Weight |
|---|---:|
| 0--1 | 3 |
| 1--2 | 2 |
| 1--3 | 4 |
| 3--4 | 1 |
| 3--5 | 6 |
| 5--6 | 2 |
| 5--7 | 0 |
| 7--8 | 5 |

The tree has 9 vertices, 8 edges, and no cycles. The path from 0 through 1,3,5,7 to 8 sums to:

\[
3+4+6+0+5=\boxed{18}.
\]

### First Sweep from 0

Distance array by ID 0..8:

~~~text
[0, 3, 5, 7, 8, 13, 15, 13, 18]
~~~

The farthest vertex is **a=8**, with sum 18.

### Second Sweep from 8

Distance array from 8:

~~~text
[18, 15, 17, 11, 12, 5, 7, 5, 0]
~~~

The farthest vertex is **b=0**, with sum 18.

Returned diameter path:

~~~text
8 -> 7 -> 5 -> 3 -> 1 -> 0
~~~

This path has **5 edges, 6 vertices, and total weight 18**. If a problem counts only edges, the answer is 5, not 18.

Path `2→1→3→5→7→8` has sum `2+4+6+0+5=17`; path `0→1→3→5→6` has sum `3+4+6+2=15`. Both are smaller than 18.

**Common pitfall:** Vertices 7 and 5 can have equal distance from some sources because edge `5--7` has weight 0. Treat weight **0** as valid; never use `weight==0` to mean “no edge.”

## 8. Negative Weights: Counterexample Breaking Both Tie-Breakers

Consider a 5-vertex tree:

~~~text
1 --(-1)-- 0 --(-10)-- 2 --(5)-- 3
                          |
                         (5)
                          |
                          4
~~~

Paths from 0 to vertices 0..4 have sums:

~~~text
[0, -1, -10, -5, -5]
~~~

If we allow picking the source itself as farthest, **0 is the farthest vertex from 0** (sum 0); running two sweeps from 0 never finds the sum-10 path in the other branch.

Even if we **exclude the source from candidates**, the farthest vertex from 0 is 1 at sum −1. A sweep from 1 picks 0 at sum −1; two sweeps return path **1→0 with sum −1**.

Yet the path:

~~~text
3 -> 2 -> 4
~~~

has sum **5+5=10**, larger than −1. That is the true maximum-sum path between two distinct vertices.

Therefore:
- **DFS/BFS still computes sums on a tree accurately**, even with negative weights.
- **Picking the farthest vertex twice is wrong** when weights can be negative.
- Merely excluding s from `argmax` or changing tie-breaking **does not restore the guarantee**.

When negative weights are allowed, do not use two sweeps as an optimality method. Use tree DP from the following sections.

## 9. All-Negative Edges and Empty Paths

Two-vertex tree:

~~~text
0 --(-5)-- 1
~~~

If distinct endpoints are required, the only path has sum **−5**. If identical endpoints are allowed, staying at 0 has sum **0**, larger than −5.

Hence:
- **`D_1=-5`** when at least one edge is required.
- **`D_0=0`** when zero-edge paths are allowed.

A DP algorithm that initializes its best answer to **0** will be **wrong for `D_1`** when all edges are negative. Use a presence flag or explicit `−∞` representation so an empty path does not hijack the answer.

For a **single-vertex** tree, `D_0=0` while `D_1` **does not exist**. The Java program returns `Optional.empty()` for signed DP on one vertex instead of fabricating an edge path.

## 10. Tree DP for Maximum Sum with Signed Weights

Root the tree at 0; orienting edges parent→child is only for computation, while the tree remains **undirected**. Traverse to build the vertex order and parent array, then process in **reverse DFS order** so every child is computed before its parent.

### 10.1. State `gain[u]`

Let **`gain[u]`** be the maximum sum of a path **starting at u and going downward into u's subtree**, **allowed to stop immediately at u**. If it stops at u, the path has 0 edges and sum 0:

\[
\boxed{gain[u]=\max\left(0,\max_{v\text{ is a child of }u}\bigl(w(u,v)+gain[v]\bigr)\right).}
\]

Meaning:
- If every downward branch is negative, `gain[u]=0`.
- If at least one branch yields a positive total, pick the branch with the largest sum.
- `gain[u]` is only the **best downward path starting at u**, **not** the diameter of the whole tree.

Store **`gainEnd[u]`** as the final endpoint of the branch achieving `gain[u]`, enabling path reconstruction.

### 10.2. Every Optimal Path Appears at the LCA of Its Two Endpoints

Any simple path connecting two distinct vertices `x≠y` has a **Lowest Common Ancestor (LCA) u** under root 0. There are two cases:

1. **One branch:** one endpoint is u itself, and the other lies in one child subtree of u. The path from u through child v contributes:

\[
c(u,v)=w(u,v)+gain[v].
\]

2. **Two branches:** the two endpoints lie in **two distinct child subtrees** `v1` and `v2` of u. The path through u has sum:

\[
c(u,v_1)+c(u,v_2).
\]

Therefore, at each u:
- Consider **each `c(u,v)`** as a candidate path containing **at least one edge**.
- If u has at least two children, take the **top two contributions from two distinct children** and consider their sum as a candidate.
- Afterward, update `gain[u]` to `max(0, largest contribution)` to pass up to u's parent.

Never combine two branches from the **same child**, as the two halves would overlap and fail to form a simple path. Never require both contributions to be positive: sometimes the entire tree is negative, and **a single negative-edge candidate must still be recorded**.

### 10.3. Reconstructing the Path in Signed DP

Whenever a better candidate is found, store its **two endpoints**. There is no need to copy whole path lists at every DP node. Once the maximum sum is found, run one traversal from one endpoint a to build a parent array and trace the simple path to b.

The program normalizes the two endpoints `(minID,maxID)` for deterministic printing. Tie-breaking in DP chooses the smaller-endpoint candidate among evaluated candidates; it is **not designed to guarantee the globally lexicographically smallest pair across all tied paths containing `gain=0` segments**. If a stricter endpoint tie-breaker is needed, extend the tie-breaking state and prove it separately.

### 10.4. Two Signed DP Examples

**Negative example from Section 8:** vertex 2 has two downward branches to 3 and 4, each with contribution `+5`. Combining both branches through 2 gives **10**, path `[3,2,4]`.

**Weight chain `[6,−2,6]`:**

~~~text
0 --(6)-- 1 --(-2)-- 2 --(6)-- 3
~~~

The path from 0 to 3 has sum **6−2+6=10**, larger than either `+6` edge alone. Therefore you must never “discard all negative edges” before searching for the maximum-sum path. An optimal path **can include negative segments** when the positive ends compensate enough.

### 10.5. Answer When Zero-Edge Paths Are Allowed

Tree DP here solves `D_1` (two distinct endpoints). When n≥2 and `D_0` is desired, simply take:

\[
D_0=\max(0,D_1).
\]

If `D_1<0`, the empty path at any single vertex gives sum 0 and is optimal for `D_0`. When n=1, `D_0=0` while `D_1` does not exist.

## 11. Complete Java 17 Program

The program exposes two separate APIs:

**`twoSweepsNonnegative(n,edges)`:** validates the tree and **rejects any negative edge**, then runs two sweeps, chooses the farthest endpoints, and returns the path.

**`signedDistinctDiameter(n,edges)`:** validates the tree while **allowing negative edges**, runs tree DP, and returns the maximum-sum path with **at least one edge** as `Optional<Diameter>`.

Each input edge row has the form `{u,v,w}`, stored in `long[][]` to support `long` weights. Edges are **undirected** and listed **once** per edge; the code adds both directions to the adjacency list.

Both algorithms use an **explicit stack**, preventing call-stack overflow on very long path trees. All weight sums use **`Math.addExact`** to report overflow instead of silently returning wrapped numbers.

Save as **`TreeDiameterWeightAssumptionsDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Optional;

public final class TreeDiameterWeightAssumptionsDemo {
    private TreeDiameterWeightAssumptionsDemo() {
    }

    private record Edge(int to, long weight) {
    }

    public record Diameter(
            long length, int from, int to, List<Integer> path) {
    }

    private record Walk(long[] distance, int[] parent) {
    }

    private static final class Dsu {
        final int[] parent;
        final int[] size;
        int components;

        Dsu(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean union(int x, int y) {
            int a = find(x);
            int b = find(y);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]) {
                int temp = a;
                a = b;
                b = temp;
            }
            parent[b] = a;
            size[a] += size[b];
            components--;
            return true;
        }
    }

    private static List<List<Edge>> buildTree(
            int n, long[][] rows, boolean requireNonnegative) {
        if (n <= 0 || rows == null || rows.length != n - 1) {
            throw new IllegalArgumentException(
                    "Need n>=1 and exactly n-1 edges");
        }

        List<List<Edge>> tree = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            tree.add(new ArrayList<>());
        }

        Dsu dsu = new Dsu(n);
        for (long[] row : rows) {
            if (row == null || row.length != 3) {
                throw new IllegalArgumentException(
                        "Expected u, v, weight");
            }

            long u = row[0];
            long v = row[1];
            long weight = row[2];

            if (u < 0 || v < 0 || u >= n || v >= n) {
                throw new IllegalArgumentException(
                        "Vertex out of range");
            }
            if (requireNonnegative && weight < 0) {
                throw new IllegalArgumentException(
                        "Two sweeps require nonnegative weights");
            }
            if (!dsu.union((int) u, (int) v)) {
                throw new IllegalArgumentException(
                        "Cycle, parallel edge, or self-loop");
            }

            tree.get((int) u).add(new Edge((int) v, weight));
            tree.get((int) v).add(new Edge((int) u, weight));
        }

        if (dsu.components != 1) {
            throw new IllegalArgumentException("Disconnected graph");
        }
        return tree;
    }

    // Compute weight sums along the UNIQUE path from source.
    private static Walk traverse(List<List<Edge>> tree, int source) {
        long[] distance = new long[tree.size()];
        int[] parent = new int[tree.size()];
        Arrays.fill(parent, -2);

        ArrayDeque<Integer> stack = new ArrayDeque<>();
        parent[source] = -1;
        stack.push(source);

        while (!stack.isEmpty()) {
            int u = stack.pop();
            for (Edge e : tree.get(u)) {
                int v = e.to();
                if (parent[v] != -2) {
                    continue;
                }
                parent[v] = u;
                distance[v] = Math.addExact(
                        distance[u], e.weight());
                stack.push(v);
            }
        }
        return new Walk(distance, parent);
    }

    private static int farthest(long[] distance, int source) {
        int best = -1;
        long value = Long.MIN_VALUE;

        for (int v = 0; v < distance.length; v++) {
            if (distance.length > 1 && v == source) {
                continue;
            }
            if (best == -1 || distance[v] > value
                    || (distance[v] == value && v < best)) {
                best = v;
                value = distance[v];
            }
        }
        return best;
    }

    private static List<Integer> buildPath(
            int[] parent, int target) {
        List<Integer> reversed = new ArrayList<>();
        for (int at = target; at != -1; at = parent[at]) {
            reversed.add(at);
        }
        Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    public static Diameter twoSweepsNonnegative(
            int n, long[][] edges) {
        List<List<Edge>> tree = buildTree(n, edges, true);
        Walk first = traverse(tree, 0);
        int a = farthest(first.distance(), 0);
        Walk second = traverse(tree, a);
        int b = farthest(second.distance(), a);

        return new Diameter(second.distance()[b], a, b,
                            buildPath(second.parent(), b));
    }

    // Build path a -> b without re-summing weights.
    private static List<Integer> pathBetween(
            List<List<Edge>> tree, int a, int b) {
        int[] parent = new int[tree.size()];
        Arrays.fill(parent, -2);
        parent[a] = -1;

        ArrayDeque<Integer> stack = new ArrayDeque<>();
        stack.push(a);
        while (!stack.isEmpty()) {
            int u = stack.pop();
            if (u == b) {
                break;
            }
            for (Edge e : tree.get(u)) {
                int v = e.to();
                if (parent[v] != -2) {
                    continue;
                }
                parent[v] = u;
                stack.push(v);
            }
        }
        return buildPath(parent, b);
    }

    private static final class Best {
        boolean present = false;
        long length;
        int from;
        int to;

        void consider(long candidate, int x, int y) {
            int a = Math.min(x, y);
            int b = Math.max(x, y);
            if (!present || candidate > length
                    || (candidate == length
                        && (a < from
                            || (a == from && b < to)))) {
                present = true;
                length = candidate;
                from = a;
                to = b;
            }
        }
    }

    // Path with at least one edge; negative weights allowed.
    public static Optional<Diameter> signedDistinctDiameter(
            int n, long[][] edges) {
        List<List<Edge>> tree = buildTree(n, edges, false);
        if (n == 1) {
            return Optional.empty();
        }

        int[] parent = new int[n];
        Arrays.fill(parent, -2);
        parent[0] = -1;
        int[] order = new int[n];
        int count = 0;

        ArrayDeque<Integer> stack = new ArrayDeque<>();
        stack.push(0);
        while (!stack.isEmpty()) {
            int u = stack.pop();
            order[count++] = u;
            for (Edge e : tree.get(u)) {
                int v = e.to();
                if (parent[v] == -2) {
                    parent[v] = u;
                    stack.push(v);
                }
            }
        }

        long[] gain = new long[n];
        int[] gainEnd = new int[n];
        Best best = new Best();

        for (int pos = count - 1; pos >= 0; pos--) {
            int u = order[pos];
            gainEnd[u] = u;

            boolean hasFirst = false;
            boolean hasSecond = false;
            long first = 0;
            long second = 0;
            int firstEnd = -1;
            int secondEnd = -1;

            for (Edge e : tree.get(u)) {
                int v = e.to();
                if (parent[v] != u) {
                    continue;
                }

                long contribution = Math.addExact(
                        e.weight(), gain[v]);
                int end = gain[v] > 0 ? gainEnd[v] : v;

                // Single branch u -> child, always at least one edge.
                best.consider(contribution, u, end);

                if (!hasFirst || contribution > first
                        || (contribution == first && end < firstEnd)) {
                    second = first;
                    secondEnd = firstEnd;
                    hasSecond = hasFirst;
                    first = contribution;
                    firstEnd = end;
                    hasFirst = true;
                } else if (!hasSecond || contribution > second
                        || (contribution == second && end < secondEnd)) {
                    second = contribution;
                    secondEnd = end;
                    hasSecond = true;
                }
            }

            // Two branches from two distinct DFS children.
            if (hasSecond) {
                best.consider(Math.addExact(first, second),
                              firstEnd, secondEnd);
            }

            // Gain is allowed to take zero edges, so >= 0.
            if (hasFirst && first > 0) {
                gain[u] = first;
                gainEnd[u] = firstEnd;
            }
        }

        return Optional.of(new Diameter(
                best.length, best.from, best.to,
                pathBetween(tree, best.from, best.to)));
    }

    private static String describe(Diameter result) {
        return "length=" + result.length()
                + ", endpoints=(" + result.from()
                + "," + result.to() + ")"
                + ", path=" + result.path();
    }

    public static void main(String[] args) {
        long[][] weighted = {
                {0, 1, 3}, {1, 2, 2}, {1, 3, 4},
                {3, 4, 1}, {3, 5, 6}, {5, 6, 2},
                {5, 7, 0}, {7, 8, 5}
        };

        System.out.println("Weighted main: "
                + describe(twoSweepsNonnegative(9, weighted)));

        System.out.println("Zero-weight ties: "
                + describe(twoSweepsNonnegative(3,
                        new long[][] {{0, 1, 0}, {1, 2, 0}})));

        System.out.println("One vertex: "
                + describe(twoSweepsNonnegative(
                        1, new long[][] {})));

        long[][] counterexample = {
                {0, 1, -1}, {0, 2, -10},
                {2, 3, 5}, {2, 4, 5}
        };

        System.out.println("Signed DP: "
                + describe(signedDistinctDiameter(
                        5, counterexample).orElseThrow()));

        System.out.println("All-negative DP: "
                + describe(signedDistinctDiameter(
                        2, new long[][] {{0, 1, -5}}).orElseThrow()));

        System.out.println("Mixed-sign chain: "
                + describe(signedDistinctDiameter(
                        4, new long[][] {
                                {0, 1, 6}, {1, 2, -2}, {2, 3, 6}
                        }).orElseThrow()));

        System.out.println("Signed single vertex: "
                + (signedDistinctDiameter(
                        1, new long[][] {}).isEmpty() ? "none" : "error"));

        try {
            twoSweepsNonnegative(5, counterexample);
            System.out.println("Two-sweep negative rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Two-sweep negative rejected: true");
        }

        try {
            twoSweepsNonnegative(4, new long[][] {
                    {0, 1, 1}, {1, 2, 1}, {2, 0, 1}
            });
            System.out.println("Cycle rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Cycle rejected: true");
        }

        try {
            twoSweepsNonnegative(4, new long[][] {
                    {0, 1, 1}, {1, 2, 1}
            });
            System.out.println("Disconnected rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Disconnected rejected: true");
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 TreeDiameterWeightAssumptionsDemo.java
java TreeDiameterWeightAssumptionsDemo
~~~

**Expected stdout:**

~~~text
Weighted main: length=18, endpoints=(8,0), path=[8, 7, 5, 3, 1, 0]
Zero-weight ties: length=0, endpoints=(1,0), path=[1, 0]
One vertex: length=0, endpoints=(0,0), path=[0]
Signed DP: length=10, endpoints=(3,4), path=[3, 2, 4]
All-negative DP: length=-5, endpoints=(0,1), path=[0, 1]
Mixed-sign chain: length=10, endpoints=(0,3), path=[0, 1, 2, 3]
Signed single vertex: none
Two-sweep negative rejected: true
Cycle rejected: true
Disconnected rejected: true
~~~

### 11.1. Why Use Two APIs Instead of One “Guessing” Method?

When the input has negative edges, the two-sweep method **is no longer guaranteed**. Silently ignoring negative edges or running two sweeps and returning its result as optimal is wrong. Two APIs separate the contracts:
- `twoSweepsNonnegative` **rejects** `w<0`, guaranteeing the theorem applies.
- `signedDistinctDiameter` solves a different objective with the explicit convention of distinct endpoints, handling negative weights.

The program does not inspect edge signs to guess which algorithm to run; callers explicitly select the problem and contract they need.

### 11.2. Validating a Genuine Tree

`buildTree` requires `n≥1` and **exactly n−1 edges**; DSU then rejects any edge creating a cycle, self-loop, or parallel edge. Having n−1 edges and no cycles implies connectivity, hence a tree. The code still checks `components==1`.

For an undirected tree, the input provides **one row per edge**. The method adds both directed arcs to the adjacency list. Passing both `(u,v,w)` and `(v,u,w)` as separate rows is treated as a parallel edge / cycle and rejected.

For `n=0`, there is no valid starting vertex under this API. If a problem needs “diameter of an empty forest,” define that case separately rather than treating `n=0` as a normal tree.

### 11.3. Explicit Stack Instead of Recursion

Both `traverse` sweeps and signed DP use `ArrayDeque<Integer>` as an **explicit stack**. They do not depend on JVM call-stack depth and thus handle long path trees reliably; memory remains O(n) in vertex count.

### 11.4. Negative Weights and `gain`

`gain[u]` may stop at u with sum 0. However, `Best` considers **every real edge contribution**, even negative ones, so `signedDistinctDiameter` accurately returns −5 for a tree with a single −5 edge instead of turning −5 into 0.

### 11.5. Path Reconstruction and Tie-Breaking Limitations

Two-sweep path reconstruction reads `parent` from the **second sweep**. Signed DP stores the two optimal endpoints and traverses the tree once to extract the unique path. Both return one optimal path rather than enumerating all tied paths.

In signed DP, tie-breaking prefers smaller vertex IDs among **evaluated candidates**, rather than guaranteeing the globally smallest endpoint pair over every way of traversing 0-contribution segments. If a strict lexicographical endpoint rule is required, extend the tie-breaking state with dedicated proofs.

### 11.6. Overflow

Path sums and contributions use `Math.addExact`; if `long` overflows, `ArithmeticException` is thrown. The program's contract assumes all relevant sums fit in `long`. For huge weights, use `BigInteger` or design within appropriate numeric bounds; never let wrap-around produce a bogus “farthest” result.

## 12. Proof of Correctness for Signed Tree DP

There are two parts to prove.

### 12.1. Invariant of `gain[u]`

After all children of u are processed, `gain[u]` is the maximum sum of a path starting at u, descending into u's subtree, and **allowed to traverse zero edges**.

Proof by induction:
- For a leaf, there are no downward branches; stopping at u has sum 0.
- For an internal node u, a downward path either ends at u with sum 0, or crosses one edge `(u,v)` to a child v and continues optimally inside v's subtree. By the induction hypothesis, the best continuation after that edge is `gain[v]`, so taking the max of 0 and all `w(u,v)+gain[v]` is exact.

### 12.2. Every Path with Distinct Endpoints Is Considered

For any simple path from x to y, let u be the LCA of x,y under the root. If one endpoint equals u, the path is a single branch from u down to a child subtree. If the endpoints lie in two distinct child subtrees, the path consists of two branches from two **distinct** children joined at u.

Each child branch's best total is `contribution(u,v)`; if there are two branches, the sum of the two largest contributions from distinct children optimizes all paths whose LCA is u. Since every vertex u is evaluated, the global maximum is guaranteed to be considered as a candidate.

The code always considers paths **with at least one edge**, so it never picks an empty path when all weights are negative. For `n≥2`, the tree has at least one edge, so `Best` receives a real candidate and returns the exact maximum sum.

**Conclusion:** O(n) tree DP returns the maximum path weight sum between two distinct vertices regardless of edge-weight signs.

## 13. Time and Space Complexity

For a tree with n vertices and n−1 edges:
- Building adjacency lists: O(n).
- DSU with path compression and union by size validating the tree: O(nα(n)) amortized time.
- One stack-based DFS pass: O(n).
- Two DFS sweeps and `argmax`: O(n).
- Producing reverse traversal order and computing `gain`: O(n).
- Reconstructing the final path: O(n) worst case.

Thus **both the two-sweep core and signed DP take O(n) time and O(n) space** on a validated tree. Including DSU input validation gives O(nα(n)) amortized time.

The `distance`, `parent`, `order`, `gain`, and `gainEnd` arrays plus adjacency lists and stack take O(n) memory. No Dijkstra min-heap and no O(n²) all-pairs search are needed for the optimal solution.

However, a **testing oracle** running traversals from all sources on small trees takes O(n²) time: that is an independent verifier, not the complexity of the main algorithm.

## 14. Common Mistakes

1. **Using two-sweep farthest-vertex on trees with negative weights** and claiming optimality.
2. **Trying to fix negative weights merely by excluding the source from `argmax`**; the 5-vertex counterexample still fails.
3. **Confusing edge count with weight sum**, e.g., a 5-edge path with weight sum 18.
4. **Reaching for Dijkstra whenever a tree has weights**, even though paths are unique and O(n) DFS suffices.
5. **Using `dist[v]=dist[u]+1` when the problem measures total weight**, solving the wrong problem.
6. **Assuming the last vertex popped/dequeued is farthest** on a tree with non-uniform weights.
7. **Running tree diameter algorithms on cyclic graphs** without structural validation.
8. **Assuming n−1 edges implies a tree** without checking acyclicity and connectivity.
9. **Forgetting to save `parent` from the second sweep**, making `a→b` path reconstruction impossible.
10. **Mixing `parent` from the first sweep with the second sweep**, producing a path inconsistent with the endpoints.
11. **Treating weight 0 as a missing edge**, corrupting distances and structure.
12. **Not specifying tie-breaking**, causing unit tests to demand one fixed endpoint pair despite multiple optimal diameters.
13. **Assuming optimal endpoints must be the globally smallest/largest IDs**, which does not follow from diameter definitions.
14. **Initializing `best` in signed distinct DP to 0**, wrongly returning 0 when all edges are negative.
15. **Using `max gain[u]` as the diameter**, whereas `gain` is only a downward path that can be empty.
16. **Failing to consider single-branch negative candidates** in signed DP, missing valid solutions on all-negative n≥2 trees.
17. **Combining two branches from the same DFS child**, forming a non-simple path.
18. **Failing to combine two branches through the LCA**, missing the longest path spanning two child subtrees.
19. **Deleting all negative edges upfront** before searching for the best path; e.g., `[6,−2,6]` still has optimal path sum 10.
20. **Not separating `n=1` across the two conventions**; signed distinct has no endpoint pair.
21. **Not validating tree inputs** against self-loops, parallel edges, and isolated components.
22. **Using unguarded recursive DFS** on a very long path tree and hitting `StackOverflowError`.
23. **Using `int` for large weight sums**, causing overflow; use `long` with checks.
24. **Not checking `long` overflow**, letting wrap-around produce fake “farthest” lengths.
25. **Checking only length without verifying the returned path is a simple path of real edges**, letting reconstruction bugs slip through.
26. **Treating tie-shifted endpoints as an algorithm bug**, even when the optimal total length is right.

## 15. Independent Oracle Testing

On small trees, the simplest way to check optimal length is **trying all vertex pairs**:
1. From each source s, traverse the tree once to compute sums on unique simple paths from s to all v.
2. If distinct endpoints are required, take max over **`u<v`**. If identical endpoints are allowed, take max over **`u≤v`**.
3. Compare the length against **two sweeps** when w≥0 or **tree DP** when weights can be negative.
4. Verify the returned path uses real edges, repeats no vertices, matches endpoints, and sums to `length`.

The oracle takes O(n²) across n sources of O(n) traversals, which is plenty fast for small n and **independent of DP branch selection**.

Test datasets should include:
- The 9-vertex nonnegative weighted tree with a 0 edge, diameter **18**.
- A 3-vertex tree with all 0 weights, result **0** with distinct endpoints.
- Single vertex, no edges: two-sweeps=0, signed distinct=none.
- Counterexample with weights `−1,−10,+5,+5`: signed distinct=**10**, two-sweeps unused.
- Two vertices with one edge `−5`: signed distinct=**−5**.
- Chain `[6,−2,6]`: signed distinct=**10**.
- Star tree with alternating positive/negative weights.
- Long path tree to check stack memory and performance.
- Graphs with self-loops or cycles: rejected.
- Multi-component forests or missing edges: rejected.
- Sums exceeding `long` bounds: arithmetic overflow detected.

### Random Testing on Small Trees

Generate random trees by picking a parent `p` in `[0,v)` for each `v>0`, then:
- Assign random weights in `0..k`, checking two sweeps against the all-pairs oracle.
- Assign random weights in `−k..k`, checking signed DP against the all-pairs `u<v` oracle.

Comparing only the returned path strings can falsely flag ties because multiple pairs achieve the diameter. Compare **length** first, then validate the path independently.

### Path Invariants

For `Diameter(length,from,to,path)`:
- First element of `path` equals `from`, last equals `to`.
- No vertex repeats along the simple path.
- Every consecutive pair is an input edge.
- Sum of edge weights along `path` equals `length`.
- For two sweeps with n≥2, `from≠to`.
- When `signedDistinctDiameter` is present, `path` has **at least two vertices**.
- When n=1, `twoSweepsNonnegative` returns `length=0/path=[0]`, while `signedDistinctDiameter` returns `Optional.empty()`.

## 16. Self-Check Questions

**Question 1.** Under what weight assumption is two-sweep tree diameter correct?

**Answer:** A valid undirected tree with **nonnegative** edge weights. The unweighted case is all edges having length 1.

**Question 2.** On a weighted tree, why does DFS also compute sums to all vertices?

**Answer:** Because between any two vertices there is **only one simple path**, so accumulating weights along parent–child edges gives the exact sum without choosing among multiple paths.

**Question 3.** If a problem asks for edge count while the input gives weights, what should you do?

**Answer:** Ignore weights in the distance metric and treat every edge as length 1. Never use weight sums when the problem measures **edge count**.

**Question 4.** Why do negative weights break the farthest-endpoint theorem?

**Answer:** A branch leading to a high-sum region can be separated from the source by a large negative edge, making its sum small or negative from the source and causing the farthest vertex from the source to lie elsewhere, not at a diameter endpoint.

**Question 5.** In the 5-vertex counterexample, what is the sum of path `3→2→4`?

**Answer:** `5+5=10`. Two sweeps from 0 (excluding the source when picking farthest) return `−1`, which is wrong.

**Question 6.** What is the answer for a two-vertex tree with edge weight −5?

**Answer:** With distinct endpoints, `−5`. If `u=v` (0-edge path) is allowed, `0`.

**Question 7.** What is the `gain[u]` state in signed DP?

**Answer:** The maximum sum of a path starting at u and going downward into its subtree, allowed to stop at u: `max(0,max_child(w+gain[child]))`.

**Question 8.** Why can't `gain[u]` directly replace the signed distinct answer?

**Answer:** `gain` can be a 0-edge / sum-0 path, whereas the distinct-endpoint problem requires at least one real edge and can have a negative answer.

**Question 9.** How many direct child subtrees can an optimal path through u use?

**Answer:** At most **two** distinct child subtrees; a simple path has two branches meeting at LCA u, or one branch when one endpoint is u.

**Question 10.** In the n=9 nonnegative weighted example, is the answer 5 or 18?

**Answer:** If measuring **edge count** on path `0–8`, it is 5; if measuring **total weight**, it is 18.

**Question 11.** Can you conclude a graph is a tree just because `m=n−1`?

**Answer:** Not yet. You must check acyclicity and connectivity. A cycle in one part and an isolated vertex elsewhere can still give `m=n−1`.

**Question 12.** What is the complexity of the two-sweep and signed DP algorithms?

**Answer:** O(n) time and O(n) space once the tree adjacency list is built. DSU input validation adds O(nα(n)) amortized time if included.

**Question 13.** Are zero-weight edges valid for two sweeps?

**Answer:** Yes. The condition is **`w≥0`**, not `w>0`. When all `w=0`, the diameter has length 0.

**Question 14.** Can an optimal signed path contain negative edges?

**Answer:** Yes. Chain `6,−2,6` has an end-to-end path of sum 10, beating a single `+6` edge, so the negative segment belongs to the optimal path.

**Summary:** On **unweighted or nonnegative-weight trees**, diameter is found by **two O(n) traversals** with path reconstruction from the second sweep's `parent`. With **negative edges**, tree path sums are still computed accurately, but picking farthest endpoints twice no longer guarantees optimality. To find the maximum-sum path between two distinct vertices, use **tree DP with `gain[u]` and at most two distinct branches**, keeping the 0-edge convention clear and verifying the input is truly a tree.
