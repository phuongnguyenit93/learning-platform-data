# Finding Eulerian Paths with Hierholzer's Algorithm

An **Euler trail** (Eulerian path) in a graph is a **walk that uses every edge exactly once**. The walk is allowed to visit **a vertex multiple times**, yet **must never reuse an edge**. If the walk starts and ends at the same vertex, it is called an **Euler circuit** (Euler tour / Eulerian cycle).

**Hierholzer's algorithm** builds an Euler trail or circuit by continuously following unused edges, splicing sub-cycles when needed, and emitting vertices in **backtracking order**. With adjacency lists and **edge ID tracking**, it can be implemented in **O(n+m)** time for a graph with n vertices and m edges, even with **parallel edges and self-loops**.

This lesson focuses on:

1. Distinguishing **Euler trail**, **Euler circuit**, **simple path**, and **Hamilton path**.
2. Existence conditions in **undirected** and **directed** graphs.
3. Selecting the right **starting vertex** and handling isolated vertices.
4. Traversing unused edges, **recording a vertex when no unused edges remain**, and reversing.
5. Managing **edges by unique ID**, rather than only marking visited vertices.
6. Correctness proof, O(n+m) analysis, standalone **Java 17+** code, and brute-force verification.

## 1. What Are Euler Trails and Euler Circuits?

Given a graph G=(V,E), a **walk** is a sequence of vertices:

**v₀, v₁, ..., vₖ**,

where for every i, an edge connects vᵢ to vᵢ₊₁ in the required direction if the graph is directed.

A **trail** is a walk that **repeats no edges**. Vertices may repeat.

An **Euler trail** is a trail using **all m edges exactly once**. Consequently it has:

- **m traversed edges**;
- **m+1 vertex positions** in the route sequence when m>0.

An **Euler circuit** is an Euler trail with **v₀=vₘ**.

Undirected graph example with edges:

~~~text
(1,2), (2,3), (3,1), (3,4), (4,5), (5,3)
~~~

An Euler circuit:

~~~text
1 -> 2 -> 3 -> 4 -> 5 -> 3 -> 1
~~~

Edges in order:

~~~text
1-2, 2-3, 3-4, 4-5, 5-3, 3-1
~~~

Vertex 3 is visited **twice**, yet each edge is used exactly once. That is a completely valid Euler circuit.

### Distinguishing from Simple Paths and Hamilton Paths

| Concept | Main constraint | May repeat vertices? | Must use all edges? |
| --- | --- | --- | --- |
| Walk | Each consecutive pair has an edge | Yes | No |
| Trail | No repeated edges | Yes | No |
| Euler trail | Uses every edge once | Yes | **Yes** |
| Euler circuit | Closed Euler trail | Yes | **Yes** |
| Simple path | No repeated vertices (except cycle endpoints) | No | No |
| Hamilton path | Visits every vertex once | No | No |

**Euler cares about edges; Hamilton cares about vertices.** Hierholzer's algorithm cannot be used to solve the Hamilton path problem directly.

### Isolated Vertices

A vertex of degree 0 touches no edges. An Euler trail only has to use **all edges**, not visit every isolated vertex. Hence a graph consisting of an Euler circuit plus several isolated vertices **still has an Euler circuit** on its edge-bearing component.

## 2. Existence Conditions in Undirected Graphs

For an undirected graph with **at least one edge**, necessary and sufficient conditions for an Euler trail are:

**(A) All vertices with nonzero degree belong to a single connected component.**

**(B) The number of odd-degree vertices is exactly 0 or 2.**

Specifically:

- **0 odd-degree vertices:** an **Euler circuit** exists, starting at any vertex with positive degree.
- **2 odd-degree vertices:** an **open** Euler trail exists, starting at one odd vertex and ending at the other.
- **1, 3, 4, ... odd-degree vertices:** no Euler trail exists. By the handshaking lemma, the number of odd-degree vertices is always **even**, so 1 or 3 cannot occur in a valid undirected graph.

Condition (A) checks only vertices **incident to edges**. Requiring all of V to be connected would falsely reject graphs with isolated vertices.

### Why Must There Be 0 or 2 Odd-Degree Vertices?

Consider an Euler trail from s to t:

- Every time the walk **enters** an internal vertex, it must **exit** via another edge; incident edges at that vertex pair up.
- If `s=t` (a circuit), even at the start vertex the initial outgoing edge pairs with the final incoming edge. Every degree is even.
- If `s≠t`, vertex s has **one extra departure** and vertex t has **one extra arrival**; those two vertices have odd degree. All other vertices have even degree.

This is the **necessary condition**. Connectivity plus matching odd-vertex count is also **sufficient**, and Hierholzer's algorithm constructs the route.

### Degree Examples

Path graph:

~~~text
1 -- 2 -- 3 -- 4

degree = [1,2,2,1]
~~~

There are two odd vertices 1 and 4, giving an Euler trail:

**1 → 2 → 3 → 4**.

Square graph:

~~~text
1 -- 2
|    |
4 -- 3

degree = [2,2,2,2]
~~~

All degrees are even and edge-bearing vertices are connected, yielding an Euler circuit:

**1 → 2 → 3 → 4 → 1**.

A star graph with center 1 and three leaves 2,3,4 has four odd-degree vertices: center degree 3, three leaves degree 1. No Euler trail exists.

## 3. Caution: Counting Odd Vertices Alone Is Not Enough

Consider two **disconnected** triangles:

~~~text
1 -- 2          4 -- 5
 \  /            \  /
  3               6

E = {(1,2),(2,3),(3,1),
     (4,5),(5,6),(6,4)}
~~~

Every vertex has degree 2, so the number of odd-degree vertices is 0. Yet **no single walk** can use all six edges: there is no edge crossing from the first triangle to the second.

Thus **`m=6` with all even degrees is insufficient**. Nonzero-degree vertices must lie in **one connected component**.

Two ways to handle this:

1. **Check connectivity upfront** via BFS/DFS over nonzero-degree vertices, then run Hierholzer.
2. Check the **result length or used edge ID count** after running Hierholzer: if fewer than m edges were consumed, conclude no full-graph Euler trail exists.

The Java program below uses the second approach: verify degree conditions, pick a valid start vertex, run Hierholzer, and confirm **exactly m edges were consumed** and the path has **m+1 vertices**. Checking this postcondition is not a heuristic; it is a **complete check** catching missed edge-bearing components.

### Zero-Edge Case

When `m=0`:

- If `n>0`, a trivial **single-vertex** walk such as `[1]` can be returned. Zero edges are used and all constraints hold.
- If `n=0`, this lesson adopts the convention of returning the **empty sequence `[]`** as an empty Euler trail.

Some problem specs require at least one edge, or define empty graphs differently. Always match the problem's output specification. This is the program's **base case**, bypassing odd-degree checks.

## 4. Existence Conditions in Directed Graphs

In directed graphs, distinguish:

- **`indegree[v]`**: number of arcs entering v.
- **`outdegree[v]`**: number of arcs leaving v.

Each arc `u→v` may be traversed **only from u to v**. Never treat it as an undirected edge.

With at least one arc, a **directed Euler circuit** exists iff:

1. **`indegree[v]=outdegree[v]`** for every vertex v.
2. All vertices **with positive indegree or outdegree** belong to one connected component **when ignoring arc directions**.

Given balanced degrees, weak connectivity on edge-bearing vertices actually suffices for an Euler circuit; there is no need to enforce a stronger condition redundantly.

An **open directed Euler trail** exists iff:

1. Exactly **one vertex s** satisfies **`outdegree[s]=indegree[s]+1`** (start).
2. Exactly **one vertex t** satisfies **`indegree[t]=outdegree[t]+1`** (end).
3. All other vertices satisfy **`indegree=outdegree`**.
4. All edge-bearing vertices belong to **one weakly connected component** (ignoring directions).

A vertex with `+1` imbalance cannot exist without a corresponding `-1` vertex: total outdegree equals total indegree equals m, so imbalances always sum to 0.

### Directed Euler Trail Example

~~~text
Arcs:
1 -> 2
2 -> 3
3 -> 1
1 -> 4
~~~

Degrees:

| Vertex | In | Out | Out−In |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 2 | +1 |
| 2 | 1 | 1 | 0 |
| 3 | 1 | 1 | 0 |
| 4 | 1 | 0 | −1 |

Since edge-bearing vertices are weakly connected and degree imbalances match the rule, an Euler trail is:

**1 → 2 → 3 → 1 → 4**.

This graph is **not strongly connected**: from 4 there is no path back to 1. Yet it still has an open Euler trail. Thus requiring "all edge-bearing vertices must lie in one SCC" for every Euler trail is **too strong and wrong**.

### Why Does Weak Connectivity Plus Degrees Suffice?

For a balanced circuit, contract strongly connected components into a DAG. If more than one SCC contained edges while the edge-bearing graph were weakly connected, the condensation DAG would have a source SCC with outgoing arcs yet no incoming arcs; that contradicts `sum(indegree)=sum(outdegree)` within that SCC. Thus balanced, weakly connected edge-bearing vertices actually form a single SCC.

For an open trail `s→t`, adding a temporary **arc `t→s`** balances every vertex's degree without breaking weak connectivity. The resulting circuit can be traversed by Hierholzer; cutting at the dummy arc yields an open trail from s to t. Code need not actually add that arc: simply start at s and run Hierholzer directly.

## 5. How Do Self-Loops and Parallel Edges Affect Degrees and Traversal?

### Undirected Graphs: Self-Loops Count **Twice** in Degree

A self-loop `{u,u}` meets u at both ends, contributing **2** to `degree[u]`. Example with 1 vertex and 1 self-loop:

~~~text
(1,1)
degree[1]=2
Euler circuit: 1 -> 1
~~~

Accidentally incrementing `degree[u]` only once for a self-loop breaks parity checks.

### Directed Graphs: Self-Loops Add 1 to Both `in` and `out`

Arc `u→u` sets:

**`indegree[u] += 1`** and **`outdegree[u] += 1`**.

It creates zero `out−in` imbalance, so it never violates Euler degree conditions by itself.

### Parallel Edges Are **Distinct Edges**

Undirected example with two parallel edges between 1 and 2:

~~~text
edge ID 0: 1 -- 2
edge ID 1: 1 -- 2

Euler circuit: 1 -> 2 -> 1
~~~

Even though both edges share endpoints, **both IDs** must be traversed. Storing only a boolean per pair `(1,2)` cannot tell the two edges apart.

This is why we **track edge IDs**, rather than just marking visited vertices or vertex pairs.

### Adjacency Construction Rules

For each **undirected edge** with ID `e` and endpoints `u,v`:

- Add **`Arc(v,e)`** to `adjacency[u]`.
- Add **`Arc(u,e)`** to `adjacency[v]`.
- If `u=v`, both `Arc` entries go into **the same list**; it remains **one physical edge**, because both `Arc`s share **ID `e`**.

For each **directed arc** `u→v` with ID `e`:

- Add **`Arc(v,e)`** only to `adjacency[u]`.
- Never add a reverse arc unless the input contains **a separate reverse arc with its own ID**.

Upon using edge ID `e`, set **`used[e]=true`**. In undirected graphs, both adjacency entries for `e` see it is used, preventing accidental reuse in the opposite direction.

## 6. Hierholzer's Intuition: Build Cycles and Splice Them

Consider first an Euler circuit in an undirected graph connected on edge-bearing vertices with all even degrees.

Start at a vertex `s` with edges:

1. Pick an **unused edge** from the current vertex, cross it, and mark it used.
2. Continue until no unused edges remain at the current vertex.
3. Because all degrees are even, the walk cannot get stuck at any vertex **other than `s`** while building a cycle; it closes back at `s`.
4. If unused edges remain anywhere in the graph, connectivity guarantees some vertex on the current cycle still has unused edges. Start a new cycle from there and **splice the new cycle into the existing cycle**.
5. Repeat until all edges are consumed.

Crucially, **a vertex on an older cycle may appear multiple times** after splicing. Never mark vertices as `visited` to forbid revisiting them.

### Example Requiring Splicing Two Cycles

~~~text
          2
         / \
        1---3
            / \
           4---5

Edges:
(1,2),(2,3),(3,1),(3,4),(4,5),(5,3)
~~~

Two cycles meet at vertex 3:

- First cycle: `1→2→3→1`.
- Second cycle: `3→4→5→3`.

Splicing the second cycle at vertex 3 of the first cycle gives:

**`1→2→3→4→5→3→1`**.

Stopping after finding a single cycle misses the remaining edges. Hierholzer handles splicing implicitly via **a stack and recording vertices upon backtracking**, avoiding complex linked-list splicing.

### Open Trails

If an undirected graph has exactly two odd-degree vertices, choose either odd vertex as `s`. Walking unused edges eventually stalls at the remaining odd vertex `t`. The same cycle-splicing logic handles any cycles encountered along the way.

For directed graphs, replace odd/even pairing with **`indegree/outdegree` balance**; an open trail has one vertex with excess outdegree as `s` and one with excess indegree as `t`.

## 7. Stack Version: Append Vertex When No Unused Edges Remain

The standard implementation avoids explicit cycle splicing.

Maintain:

- **`stack`**: vertices on the currently active walk.
- **`used[e]`**: whether edge ID `e` has been used.
- **`next[u]`**: index in `adjacency[u]` of the next entry to inspect.
- **`reversed`**: vertices that ran out of outgoing unused edges, recorded in **backtracking** order.

Pseudocode:

~~~text
stack.push(start)
usedEdges = 0
reversed = []

while stack not empty:
    u = stack.top()

    skip adjacency[u][next[u]] whose ID is already used

    if no unused edges remain at u:
        reversed.push(stack.pop())
    else:
        (v, id) = adjacency[u][next[u]]
        next[u] += 1
        used[id] = true
        usedEdges += 1
        stack.push(v)

reverse(reversed)

if usedEdges != m or length(reversed) != m+1:
    return NO

return reversed
~~~

### Why Reverse the Collected List?

A vertex is appended to `reversed` only once **all edges leaving it have been consumed**. This is completion order (postorder) along the constructed walk, not departure order.

Undirected path example:

~~~text
1 -- 2 -- 3 -- 4
~~~

Starting at 1 and stepping through unused edges, the stack grows as:

~~~text
[1]
[1,2]
[1,2,3]
[1,2,3,4]
~~~

Vertex 4 has no edges left so it pops first, followed by 3, 2, 1. We get:

~~~text
reversed = [4,3,2,1]
~~~

Reversing gives the Euler trail **`[1,2,3,4]`**.

When nested cycles exist, "pop when out of edges" automatically inserts side cycles into the exact right positions in the final route.

### Stack Invariants

Every time `v` is pushed from `u` via edge ID `e`:

- `e` is **unused** at the moment of pushing;
- `used[e]` is set `true` **before** pushing;
- `stack` advances to `v` with one edge consumed.

Every time `u` is popped:

- No `Arc` remains in `adjacency[u]` with an unused ID;
- `u` is appended to `reversed` to form the Euler trail after reversal.

Thanks to these invariants, no edge is ever used twice, and backtracking loses no cycle-splicing information.

## 8. Why Keep `next[u]` Instead of Rescanning from Index 0?

If each visit to `u` scanned `adjacency[u]` **starting from index 0** to find an unused edge, already-used edges would be checked repeatedly.

A high-degree vertex `d` can be revisited many times, driving scans of its list up to O(d²). On star-like hubs where many cycles meet at one central vertex, this causes major slowdowns.

To maintain O(n+m), maintain cursor:

**`next[u]` = index of the first `Arc` in `adjacency[u]` not yet permanently skipped**.

During scanning:

- If the ID is used, increment `next[u]`.
- If unused, take the `Arc`, increment `next[u]`, and traverse that edge.
- Never decrement `next[u]`.

Each adjacency entry is **examined at most once** by its vertex's cursor. Undirected graphs have at most 2m `Arc`s; directed graphs have m `Arc`s.

Thus beyond building adjacency lists, cursor movement is **O(m)** total, not O(m²).

### Index Usage in Java

In the Java code below:

~~~java
while (next[u] < out.size()
        && used[out.get(next[u]).id()]) {
    next[u]++;
}
~~~

When an unused `Arc` remains:

~~~java
Arc arc = out.get(next[u]++);
used[arc.id()] = true;
stack.push(arc.to());
~~~

This is an **illustrative excerpt**, not standalone; the full program in Section 11 provides all declarations.

## 9. Choosing the Right Starting Vertex

| Graph type | Degree condition | Start vertex to pick |
| --- | --- | --- |
| Undirected, circuit | All degrees even | Any vertex with `degree>0` |
| Undirected, open trail | Exactly 2 odd vertices | Either of the 2 odd vertices |
| Directed, circuit | `In=Out` everywhere | Any vertex with `outdegree>0` |
| Directed, open trail | One `Out−In=+1` and one `Out−In=−1` | The vertex with `Out−In=+1` |
| No edges | `m=0` | Any vertex if `n>0`, or `[]` if `n=0` |

Never hardcode **vertex 1** as the start if vertex 1 is isolated while other vertices hold edges. Example:

~~~text
n=5
edges={(2,3),(3,4)}
vertex 1 isolated
~~~

The Euler trail is **`2→3→4`**, which cannot start at 1 to traverse those edges.

When an undirected graph has two odd vertices, starting at an **even-degree** vertex causes the algorithm to backtrack into an invalid sequence and/or fail the full-edge check. Endpoint rules must be respected.

In directed graphs, starting at the vertex with excess **incoming** arcs instead of excess outgoing arcs goes the wrong way; an open trail must start at **`Out−In=+1`**.

## 10. Validating the Constructed Path

For a graph with m edges, Hierholzer must confirm:

1. **Number of consumed edge IDs equals m**.
2. **Final vertex sequence has m+1 elements** when m>0.
3. Every step between consecutive vertices corresponds to a real, **previously unused** edge/arc (guaranteed by ID tracking and stack mechanics when Euler preconditions hold).

If step 1 or 2 fails, the graph lacks **an Euler trail covering all edges** under the degree and start conditions.

An even stronger independent validator walks each consecutive vertex pair in the output and consumes **one unused edge ID** matching that pair. For undirected graphs, match unordered pairs; for directed graphs, match **exact direction**. At the end, every edge ID must be used once.

### Why Not Check Only `m+1` Vertices?

If ID marking or `reversed` reversal is buggy, a list of length `m+1` **is not guaranteed valid**. In correct code, length `m+1` is part of the postcondition; full correctness rests on genuine edge ID consumption and Hierholzer's splicing proof.

### Do Not Check `visitedVertexCount==n`

A graph with an Euler trail can contain isolated vertices absent from the trail. The number of distinct visited vertices need not equal `n`; the requirement is that **all edges** are used.

## 11. Complete Java 17+ Code for Both Undirected and Directed Graphs

The program below accepts:

- **`n`**: non-negative vertex count.
- **`edges`**: array of `{u,v}` pairs with vertex labels **1..n**.
- For **undirected**, each pair is an undirected edge with its own ID, even if two pairs match.
- For **directed**, each pair is arc `u→v`.
- Permits **parallel edges** and **self-loops**.
- Returns a record holding **`possible`**, **`route`** (Euler vertex sequence if present), and **`reason`** (cause if absent).

Uses **`ArrayDeque`** as an explicit stack without recursion, preventing `StackOverflowError` on long routes. `next[u]` and `used[e]` ensure each `Arc` is inspected at most once.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public class HierholzerEulerDemo {

    record Arc(int to, int id) {}

    record Result(boolean possible, List<Integer> route,
                  String reason) {}

    private static Result yes(List<Integer> route) {
        return new Result(true, List.copyOf(route), "");
    }

    private static Result no(String reason) {
        return new Result(false, List.of(), reason);
    }

    private static List<List<Arc>> newAdj(int n) {
        List<List<Arc>> adj = new ArrayList<>(n);
        for (int u = 0; u < n; u++) {
            adj.add(new ArrayList<>());
        }
        return adj;
    }

    private static void validate(int n, int[][] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }
        Objects.requireNonNull(edges, "edges");

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException(
                        "Each edge must have two endpoints");
            }
            if (edge[0] < 1 || edge[0] > n
                    || edge[1] < 1 || edge[1] > n) {
                throw new IllegalArgumentException(
                        "Endpoint is outside 1..n");
            }
        }
    }

    // A graph with no edges has a trivial empty-edge trail.
    private static Result noEdges(int n) {
        return yes(n == 0 ? List.of() : List.of(1));
    }

    // Iterative Hierholzer over adjacency with shared edge IDs.
    private static Result traverse(
            List<List<Arc>> adj, int start, int edgeCount) {

        int n = adj.size();
        int[] next = new int[n];
        boolean[] used = new boolean[edgeCount];
        int usedCount = 0;

        Deque<Integer> stack = new ArrayDeque<>();
        List<Integer> reversed = new ArrayList<>(edgeCount + 1);
        stack.push(start);

        while (!stack.isEmpty()) {
            int u = stack.peek();
            List<Arc> out = adj.get(u);

            // Skip adjacency entries whose edge ID was used.
            while (next[u] < out.size()
                    && used[out.get(next[u]).id()]) {
                next[u]++;
            }

            if (next[u] == out.size()) {
                // Finish u only when all its edges are consumed.
                reversed.add(stack.pop() + 1);
            } else {
                Arc arc = out.get(next[u]++);
                used[arc.id()] = true;
                usedCount++;
                stack.push(arc.to());
            }
        }

        // Reject other components that contain unused edges.
        if (usedCount != edgeCount
                || reversed.size() != edgeCount + 1) {
            return no("not all edges lie on one Euler trail");
        }

        Collections.reverse(reversed);
        return yes(reversed);
    }

    // Undirected multigraph, including loops and parallel edges.
    static Result findUndirected(int n, int[][] edges) {
        validate(n, edges);
        int m = edges.length;
        if (m == 0) {
            return noEdges(n);
        }

        List<List<Arc>> adj = newAdj(n);
        int[] degree = new int[n];

        for (int id = 0; id < m; id++) {
            int u = edges[id][0] - 1;
            int v = edges[id][1] - 1;

            // A self-loop contributes TWO to undirected degree.
            degree[u]++;
            degree[v]++;

            // Both entries share the SAME edge ID.
            adj.get(u).add(new Arc(v, id));
            adj.get(v).add(new Arc(u, id));
        }

        int oddCount = 0;
        int start = -1;

        for (int u = 0; u < n; u++) {
            if ((degree[u] & 1) != 0) {
                oddCount++;
                if (start == -1) {
                    start = u;
                }
            }
        }

        if (oddCount != 0 && oddCount != 2) {
            return no("undirected graph needs 0 or 2 odd vertices");
        }

        // If all degrees are even, start at a nonisolated vertex.
        if (start == -1) {
            for (int u = 0; u < n; u++) {
                if (degree[u] > 0) {
                    start = u;
                    break;
                }
            }
        }

        return traverse(adj, start, m);
    }

    // Directed multigraph: edge {u,v} means u -> v.
    static Result findDirected(int n, int[][] edges) {
        validate(n, edges);
        int m = edges.length;
        if (m == 0) {
            return noEdges(n);
        }

        List<List<Arc>> adj = newAdj(n);
        int[] indegree = new int[n];
        int[] outdegree = new int[n];

        for (int id = 0; id < m; id++) {
            int u = edges[id][0] - 1;
            int v = edges[id][1] - 1;

            adj.get(u).add(new Arc(v, id));
            outdegree[u]++;
            indegree[v]++;
        }

        int plusOne = 0;
        int minusOne = 0;
        int start = -1;

        for (int u = 0; u < n; u++) {
            int delta = outdegree[u] - indegree[u];

            if (delta == 1) {
                plusOne++;
                start = u;
            } else if (delta == -1) {
                minusOne++;
            } else if (delta != 0) {
                return no("invalid directed in/out-degree differences");
            }
        }

        if (!((plusOne == 0 && minusOne == 0)
                || (plusOne == 1 && minusOne == 1))) {
            return no("invalid directed in/out-degree differences");
        }

        // Euler circuit: all degrees balanced.
        // Use a vertex with an outgoing arc, not an isolated vertex.
        if (start == -1) {
            for (int u = 0; u < n; u++) {
                if (outdegree[u] > 0) {
                    start = u;
                    break;
                }
            }
        }

        return traverse(adj, start, m);
    }

    static void print(String label, Result result) {
        if (result.possible()) {
            System.out.println(label + ": YES; route="
                    + result.route());
        } else {
            System.out.println(label + ": NO; "
                    + result.reason());
        }
    }

    public static void main(String[] args) {
        print("U circuit", findUndirected(5, new int[][] {
                {1, 2}, {2, 3}, {3, 1},
                {3, 4}, {4, 5}, {5, 3}
        }));

        print("U open", findUndirected(4, new int[][] {
                {1, 2}, {2, 3}, {3, 1}, {3, 4}
        }));

        print("U loop and parallel",
                findUndirected(2, new int[][] {
                        {1, 1}, {1, 2}, {1, 2}
                }));

        print("U disconnected",
                findUndirected(6, new int[][] {
                        {1, 2}, {2, 3}, {3, 1},
                        {4, 5}, {5, 6}, {6, 4}
                }));

        print("U too many odd",
                findUndirected(4, new int[][] {
                        {1, 2}, {1, 3}, {1, 4}
                }));

        print("D circuit", findDirected(3, new int[][] {
                {1, 2}, {2, 3}, {3, 1}
        }));

        print("D open", findDirected(4, new int[][] {
                {1, 2}, {2, 3}, {3, 1}, {1, 4}
        }));

        print("D loop", findDirected(2, new int[][] {
                {1, 1}, {1, 2}, {2, 1}
        }));

        print("D disconnected",
                findDirected(4, new int[][] {
                        {1, 2}, {2, 1},
                        {3, 4}, {4, 3}
                }));

        print("D bad degrees", findDirected(3, new int[][] {
                {1, 2}, {1, 3}
        }));

        print("Isolated start", findUndirected(5,
                new int[][] {{2, 3}, {3, 4}}));

        print("No edges", findUndirected(3, new int[][] {}));
        print("Empty graph", findDirected(0, new int[][] {}));
    }
}
~~~

Save the code to **`HierholzerEulerDemo.java`** (UTF-8). Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 HierholzerEulerDemo.java
java HierholzerEulerDemo
~~~

**Exact output** following the edge order listed in the program:

~~~text
U circuit: YES; route=[1, 2, 3, 4, 5, 3, 1]
U open: YES; route=[3, 2, 1, 3, 4]
U loop and parallel: YES; route=[1, 1, 2, 1]
U disconnected: NO; not all edges lie on one Euler trail
U too many odd: NO; undirected graph needs 0 or 2 odd vertices
D circuit: YES; route=[1, 2, 3, 1]
D open: YES; route=[1, 2, 3, 1, 4]
D loop: YES; route=[1, 1, 2, 1]
D disconnected: NO; not all edges lie on one Euler trail
D bad degrees: NO; invalid directed in/out-degree differences
Isolated start: YES; route=[2, 3, 4]
No edges: YES; route=[1]
Empty graph: YES; route=[]
~~~

If you reorder **edges in the input**, the algorithm still returns a valid Euler trail, though the vertex sequence may differ. This problem does not ask for lexicographical order; the code favors `Arc` entries appearing earlier in each adjacency list.

### Core Mechanics of the Program

**Shared edge ID across two `Arc`s** prevents an undirected edge from being traversed twice. For self-loops, both `Arc`s live in the same list yet share the same ID.

**`next[u]`** increases monotonically, ensuring no adjacency position is rescanned endlessly. The code never removes elements from an `ArrayList` mid-traversal.

**`stack`** stores the active walk; **`reversed`** receives vertices only when no unused edges remain. Reversing `reversed` at the end gives front-to-back order.

**`findUndirected`** counts self-loops properly in degrees and picks an odd vertex if two odd vertices exist, otherwise any positive-degree vertex.

**`findDirected`** picks the vertex with `Out−In=+1` for open trails, or any vertex with an outgoing arc for circuits.

**`traverse`** post-validates consumed edge count and output vertex count, detecting disconnected edge-bearing components that cannot join into one walk.

## 12. Correctness Proof of Hierholzer's Algorithm

The proof has three parts: **no repeated edges**, **continuous valid walk**, and **all edges consumed** whenever Euler conditions hold.

### 12.1. No Edge Is Used More Than Once

Every edge has a unique ID `e`. Before crossing an `Arc` of `e`, the algorithm checks **`used[e]`**. Immediately upon choosing `e`, it sets `used[e]=true`. Any other `Arc` with the same ID is subsequently skipped.

Thus throughout execution, each ID is crossed **at most once**. In undirected graphs, storing two `Arc`s with the same ID never creates two physical edges.

### 12.2. Why Does Pop Order Form a Continuous Walk?

Whenever an unused edge exists from `u` to `v`, the algorithm pushes `v` onto the stack. When no edges remain from `u`, it pops `u` into `reversed`.

Think of each push as advancing along an **active open walk**, and each pop as **locking a vertex at the tail** of a segment that can advance no further. When a side cycle is encountered, its vertices pop into `reversed` right **before** the vertices on the parent cycle get locked. Reversing the pop sequence automatically splices the side cycle into the exact position before/after the edge leading into that cycle.

This implements the cycle-splicing proof: sub-tours can be constructed at vertices of an existing tour and **spliced** into the main tour. Because degree conditions prevent stalling at a wrong endpoint, splicing introduces no gaps between edges.

In directed graphs, each push follows a **properly oriented arc**; in undirected graphs, each push consumes one edge ID along either valid direction. The final result is a valid walk for the graph type.

### 12.3. Why Are All Edges Consumed When Existence Conditions Hold?

In an undirected graph connected on edge-bearing vertices with 0 or 2 odd vertices, starting at a proper root lets us keep consuming unused edges and splicing cycles as described; if an unused edge remained in the same component, some vertex on the constructed walk would connect to the unused edge portion, contradicting that all incident edges at those vertices were exhausted.

In directed graphs with matching `indegree/outdegree` and weak connectivity on arc-bearing vertices, the same argument applies to directed paths and spliced cycles, or can be reduced to the balanced circuit case by adding dummy arc `t→s`.

Therefore, when existence conditions hold, Hierholzer consumes **all m edges**. When degree conditions hold yet the graph has multiple edge-bearing components, starting in one component cannot reach edges in another, and the **`usedCount!=m`** postcheck catches that case.

Combining all three parts, YES guarantees **a valid Euler trail**, and NO from degree checks or postchecks proves no Euler trail exists under the model.

## 13. Complexity Analysis

Let `n=|V|` and `m=|E|` (counting each edge ID once).

### Time

- Initializing `n` adjacency lists: **O(n)**.
- Reading `m` input edges and adding `Arc`s: **O(m)**.
- Counting degrees, selecting root: **O(n+m)**.
- In Hierholzer, each adjacency position is processed at most once via `next[u]`. Undirected has 2m `Arc`s, directed has m `Arc`s: **O(m)**.
- Each real edge triggers at most one push; each stack vertex pops to output at most `m+1` times: **O(m)**.
- Reversing the result sequence: **O(m)**.

Total:

**O(n+m) time**.

### Memory

- Adjacency lists: **O(n+m)**.
- `degree` or `indegree/outdegree`: **O(n)**.
- `next[]`: **O(n)**.
- `used[]`: **O(m)**.
- Stack and path holding at most `m+1` entries: **O(m)**.

Total:

**O(n+m) memory**.

Complexity does not worsen if a vertex appears many times in the Euler trail. Every vertex revisit corresponds to consuming a fresh edge ID, keeping total work linear in the number of edges.

### What If Implemented with Recursive DFS?

A recursive Hierholzer follows edges and appends vertices on return. However, for an Euler route of length m, recursion depth reaches **O(m)**, easily triggering **`StackOverflowError`** in Java. An explicit stack as above avoids JVM call stack limits.

### What About Sorting Edges for Lexicographically Smallest Euler Trail?

Sorting adjacency lists adds O(m log m). Finding the **lexicographically smallest Euler trail** also requires careful edge selection logic, especially on directed graphs or with fixed start constraints. The simple algorithm here **does not claim to return the lexicographically smallest route**.

## 14. Independent Brute-Force Verification on Small Graphs

For small m, you can build a reference checker **using neither Euler formulas nor Hierholzer**:

1. Assign each input edge a distinct ID from `0` to `m−1`.
2. Try every possible starting vertex.
3. DFS over state **`(current vertex, set of used edge IDs)`**.
4. For undirected graphs, edge `e` may be used if the current vertex is either endpoint; step to the other endpoint.
5. For directed graphs, arc `e` may be used only if the current vertex equals its **source**.
6. If all m IDs are used, an Euler trail exists.
7. Compare brute-force existence against `findUndirected` or `findDirected`.

For `m≤9`, this is fast enough to test many small random graphs. Runtime grows with the number of edge sequences, so it is **unsuitable for large inputs**.

### Validating a Returned Route

A valid route must satisfy:

- Length equals `m+1` when `m>0`.
- Each consecutive vertex pair in the route matches **one unused edge ID**.
- Directed graphs: pair must match **exact direction**.
- Undirected graphs: edge may match in either direction.
- After consuming matching IDs step by step, **zero unused IDs remain**.
- For edgeless graphs, trivial route is `[]` if `n=0` or `[1]` if `n>0` by convention.

Checking only vertex pairs **without consuming IDs** misses bugs that reuse the same edge in graphs with parallel edges.

### Required Test Cases

| Case | Expected |
| --- | --- |
| `n=0,m=0` | YES, `[]` by convention |
| `n>0,m=0` | YES, single vertex such as `[1]` |
| Single undirected edge | YES, open trail |
| Single undirected self-loop | YES, circuit through loop |
| Two parallel edges between 1 and 2 | YES, `1→2→1` |
| Simple path | YES, starting at odd vertex |
| Undirected triangle | YES, circuit |
| Three-leaf star | NO, four odd vertices |
| Two disconnected triangles | NO, edge-bearing parts disconnected |
| Isolated vertex alongside a cycle | YES, ignores isolated vertex |
| Single arc `1→2` | YES, open trail |
| Arcs `1→2, 2→1` | YES, directed circuit |
| Two separate directed cycles | NO |
| Vertex with `Out−In=2` | NO |
| Graph with multiple parallel arcs | Distinguishes each ID |

**Never trust degree checks alone after coding.** A small bug in ID marking or reversing `reversed` can still return YES with `m+1` vertices yet skip or invent an edge; independent ID-by-ID route verification catches it.

## 15. Directed Euler Trails and Connectivity Checks

Some references state the directed Euler circuit condition as **strong connectivity on edge-bearing vertices**. That is accurate for balanced circuits. However, for **open Euler trails**, requiring strong connectivity is wrong: the route may lack a return arc from `t` to `s`.

A unified approach:

- Check directed **degree conditions**.
- Check **weak connectivity** of all vertices with `in+out>0`, or postcheck that all arcs were used after Hierholzer.
- Pick **`s`** with `Out−In=+1` for open trails.
- For circuits, pick any vertex with `Out>0`.

If input has **multiple SCCs** yet admits an open trail (e.g., `1→2, 2→3`), the algorithm still succeeds. If input consists of two separate directed cycles, degrees balance yet the postcheck fails to consume all m arcs, returning NO.

### Why Not Reverse an Arc at a Dead End?

In a directed graph, an Euler trail must obey arc directions. Standing at `u` when only an unused arc `v→u` exists, **you cannot walk `u→v`** along it. Storing arcs only in the **outgoing adjacency list** prevents this bug.

### Can Another Start Vertex Be Chosen for a Circuit?

When all `in=out` and arc-bearing vertices are weakly connected, any vertex with `outdegree>0` is a valid start for an Euler circuit. Picking the smallest label only makes output **deterministic**, without changing existence.

## 16. Applications: Domino Chaining and Sequence Assembly

### 16.1. Chaining Dominoes in a Line

Each domino `[a|b]` can be modeled as an **undirected edge** joining values `a,b`. Placing all dominoes end-to-end so adjacent halves match numbers corresponds to an Euler trail in a **multigraph** of values.

Because multiple dominoes can share values `[a|b]`, each tile needs its **own unique ID**, exactly like Hierholzer's setup.

Example:

~~~text
Dominoes: [1|2], [2|3], [3|1], [3|4]
Euler trail: 3 -> 2 -> 1 -> 3 -> 4
~~~

From the route we read off the tile sequence:

~~~text
[3|2], [2|1], [1|3], [3|4]
~~~

With undirected dominoes, tiles can be flipped to match traversal direction.

### 16.2. String Reconstruction from k-mers (de Bruijn Graph)

In sequence assembly, each substring of length `k` becomes a **directed arc**:

- Source vertex is the **length `k−1` prefix**.
- Target vertex is the **length `k−1` suffix**.
- Each `k`-mer is **an arc with its own ID**, even if identical `k`-mers repeat.

An Euler trail across all arcs orders the `k`-mers so overlaps match. Concatenating the final character of each subsequent vertex reconstructs the string (assuming `k>1` and `(k−1)`-mer vertex labels).

Note that this is a **directed graph**, possibly with parallel arcs. Never use the undirected version or collapse duplicate `k`-mers into one arc.

### 16.3. Traversing Every Route Once

When each edge is a route or task that must run once, an Euler trail yields a continuous schedule without repeating routes. However, if the network **has no Euler trail**, some edges may have to be **traversed multiple times** or supplemented. That leads to different problems, such as the **Chinese Postman Problem**, rather than direct Hierholzer on the original graph.

## 17. Common Pitfalls

1. **Marking `visited` vertices instead of `used` edges.** Euler trails may revisit vertices.
2. **Not assigning distinct IDs to parallel edges.** Duplicate-endpoint edges get merged by mistake.
3. **Giving two different IDs to the two `Arc` entries of an undirected edge.** Each edge gets traversed twice.
4. **Marking an edge used only upon backtracking.** Unmarked edges get traversed again prematurely.
5. **Forgetting to reverse the popped vertex list.** Output appears backwards or misordered.
6. **Printing push order as the Euler answer.** With spliced cycles, raw push order does not match the true closed route.
7. **Scanning adjacency lists from index 0 every time.** Degrades to O(m²) on high-degree hubs.
8. **Skipping the odd-vertex count check on undirected graphs.** May start at an invalid vertex.
9. **Counting a self-loop as degree 1 in undirected graphs.** Must be +2.
10. **Forgetting self-loops add +1 in and +1 out in directed graphs.**
11. **Hardcoding `start=1` even when vertex 1 is isolated.** Can falsely report non-existence.
12. **Starting an open undirected trail with two odd vertices at an even vertex.**
13. **Starting an open directed trail at the vertex lacking outdegree instead of the vertex with excess outdegree.**
14. **Checking degrees while forgetting connectivity.** Two separate cycles have all even degrees yet no single tour.
15. **Forcing all vertices, including isolated ones, to be connected.** Too strict.
16. **Requiring strong connectivity for open directed trails.** Wrong; degree balance + weak connectivity on arc-bearing vertices suffices.
17. **Treating arc `u→v` as undirected.** Produces illegal reversed steps.
18. **Skipping the postcheck that all m edge IDs were used.** Misses disconnected edge-bearing components.
19. **Checking path vertex count equals m instead of `m+1`.**
20. **Failing to handle zero-edge graphs** when `n=0` or `n>0`.
21. **Using recursive DFS on very long tours**, risking `StackOverflowError`.
22. **Removing `Arc`s from `ArrayList` mid-traversal**; middle removals cost O(m), breaking linear runtime.
23. **Claiming the algorithm finds a shortest path**; Euler uses all edges rather than minimizing edge count.
24. **Confusing Euler trail with Hamilton path** and forbidding vertex revisits.
25. **Assuming any directed cycle implies Eulerian**, ignoring `in/out` balance and remaining arcs.
26. **Using a single boolean `visited` for pair `(u,v)` in multigraphs**, losing parallel edges.
27. **Not validating endpoints lie in `1..n`**, causing index errors.
28. **Not storing enough state to output edge IDs** when the problem asks for edge sequence instead of vertices.

## 18. When a Problem Requires Outputting **Edge IDs**

Vertex sequence `v₀,v₁,...,vₘ` describes an Euler trail. Yet in a **multigraph** with parallel edges between the same pair of vertices, the vertex sequence **does not uniquely identify which edge ID** was used at each step.

If the problem requires printing **the list of edge IDs**, extend the implementation:

- When pushing `v` from `u` via `Arc(to=v,id=e)`, store **ID `e`** alongside the stack entry.
- When popping and recording the walk, record the ID of the **edge used to arrive at that vertex** into a reversed list (nothing at the root).
- Reverse both the vertex list and the edge ID list correspondingly.

An appropriate stack entry is:

~~~text
StackEntry = (vertex, incomingEdgeId)

rootEntry = (start, -1)

when picking edge e from u to v:
    stack.push((v, e))

when popping entry (v, incomingId):
    reverseVertices.add(v)
    if incomingId != -1:
        reverseEdgeIds.add(incomingId)

reverse reverseVertices
reverse reverseEdgeIds
~~~

After reversing, **`edgeIds[i]`** is the exact edge connecting **`vertices[i]→vertices[i+1]`** in a directed graph, or an undirected edge joining those two endpoints. Tracking `incomingEdgeId` must live on the **stack entry**, not per vertex, because the same vertex can appear multiple times in a tour.

This is an **extension pseudocode**; the standalone Java program in Section 11 returns vertex lists matching the primary goal. For problems needing distinct domino tile IDs, this edge-ID recording variant is required.

## 19. Self-Check Exercises

**Q1.** How do an Euler trail and a Hamilton path differ?  
**Answer:** Euler uses **every edge once**, allowing vertex repeats. Hamilton visits **every vertex once**, without needing to use every edge.

**Q2.** An undirected graph connected on edge-bearing vertices has 4 odd-degree vertices. Does an Euler trail exist?  
**Answer:** **No**, only 0 or 2 odd vertices are valid.

**Q3.** An undirected graph has exactly 2 odd vertices `s,t`. Where must the trail start?  
**Answer:** **At either odd vertex**, ending at the other odd vertex.

**Q4.** Given two disconnected triangles where every degree is 2, why is there no full-graph Euler circuit?  
**Answer:** Edge-bearing vertices lie in **two connected components**; no single continuous walk can cover all edges.

**Q5.** How much does an undirected self-loop at `u` contribute to `degree[u]`?  
**Answer:** **Two**.

**Q6.** Can two parallel edges joining 1 and 2 form an Euler circuit?  
**Answer:** Yes, `1→2→1`, using each edge ID once.

**Q7.** Why store edge IDs in Hierholzer?  
**Answer:** To mark **each physical edge used exactly once** when undirected edges appear twice in adjacency lists or when parallel edges share endpoints.

**Q8.** In Hierholzer's stack, when is a vertex appended to `reversed`?  
**Answer:** When **no unused edges remain** to follow from that vertex.

**Q9.** Why reverse `reversed` after the algorithm finishes?  
**Answer:** Vertices are recorded in **pop/backtracking order**, the reverse of the required trail order.

**Q10.** Can vertex 1 always be chosen as `start`?  
**Answer:** No. Vertex 1 may be isolated or lack the right degree for an open trail.

**Q11.** For directed graphs, what `in/out` relation holds at the start of an open Euler trail?  
**Answer:** **`outdegree = indegree + 1`**.

**Q12.** A directed graph `1→2` has one arc and is not strongly connected. Does an Euler trail exist?  
**Answer:** Yes: **`1→2`**. Strong connectivity is not required for open trails.

**Q13.** After running Hierholzer on an m-edge graph, what must be verified?  
**Answer:** **All m edge IDs were used** and the vertex list has **`m+1` elements**, alongside proper degree and start checks.

**Q14.** What is Hierholzer's complexity with `next[u]` and adjacency lists?  
**Answer:** **O(n+m)** time and **O(n+m)** space.

**Q15.** Why is `visited[vertex]` unsuitable for Euler traversal?  
**Answer:** A vertex may need to be visited multiple times to traverse different edges.

**Q16.** If a problem asks for edge IDs in a graph with parallel edges, is the vertex sequence enough?  
**Answer:** No. You must store **`incomingEdgeId`** with each stack entry and reverse the ID list when finalizing the tour.

## 20. Summary

To find an **Euler trail with Hierholzer's algorithm**, follow these steps carefully:

1. **Determine whether the graph is undirected or directed.** Never mix their degree rules.
2. **Check degree conditions**:
   - Undirected: **0 or 2** odd-degree vertices.
   - Directed: `in=out` everywhere for a circuit; or one vertex with `Out−In=+1` and one with `Out−In=−1` for an open trail.
3. **Pick the right start vertex**, skipping isolated vertices when edges exist.
4. **Give every edge a unique ID**. Undirected edges get two `Arc` entries **sharing one ID**; directed arcs get one `Arc`.
5. **Use a stack**: while unused edges exist, traverse and push; when none remain, pop into `reversed`.
6. **Reverse `reversed`** to recover the Euler vertex order.
7. **Postcheck all m edges consumed** and route length `m+1` to catch disconnected edge-bearing components.
8. **Use `next[u]`** to avoid rescanning adjacency lists, maintaining **O(n+m)** total time.

**Key distinction to avoid confusion:** Euler requires **using every edge once**, not visiting every vertex once. Once degree and edge-bearing connectivity conditions hold, Hierholzer constructs the route by **walking unused edges and splicing cycles via backtracking order**, not by shortest-path search or vertex-visited DFS.
