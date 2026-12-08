# Degree and Connectivity Preconditions Before Building an Eulerian Path

## 1. What Is an Eulerian Path, and Why Check Preconditions First?

In graph theory, an **Euler trail** (Eulerian path) is a walk that traverses **each edge exactly once**. The walk may revisit **a vertex multiple times**, provided it never reuses the same edge.

If an Euler trail **starts and ends at the same vertex**, it is called an **Euler circuit** (Euler tour). Some texts use "Euler path" as an umbrella term and "open Euler trail" when the endpoints differ. This lesson uses:

- **Euler trail:** each edge used once, start and end may differ.
- **Euler circuit:** an Euler trail whose start and end coincide.
- **Open Euler trail:** an Euler trail whose start and end differ.

Undirected graph example with three edges `0--1`, `1--2`, `2--0`:

```text
0 -- 1
 \  /
  2

Euler walk: 0 -> 1 -> 2 -> 0.
All three physical edges are used once;
vertex 0 appears twice, which is completely valid.
```

Difference from a **Hamiltonian path**: Hamilton requires visiting **each vertex** once, whereas Euler requires using **each edge** once. Never use Euler degree criteria to decide a Hamilton problem.

Before running a path-construction algorithm like **Hierholzer's algorithm**, you should verify **degree conditions** and **connectivity**. Only both groups of conditions combined determine whether all edges can lie on one continuous walk.

Specifically:

> **If degree conditions hold yet the edges belong to multiple disconnected components, no single Euler trail contains all edges.**

A program that only counts odd-degree vertices or compares `inDegree`/`outDegree`, and then immediately runs Hierholzer, may return a route covering only one component while silently ignoring all remaining edges.

This lesson clearly distinguishes **undirected graphs** and **directed graphs**, along with **isolated vertices, parallel edges, and self-loops**. At the end is a **Java 17** program that checks preconditions first, then constructs and verifies Euler path size, paired with a brute-force oracle on small graphs.

## 2. Data Definitions and Edge Conventions

Suppose there are `n` vertices `V=\{0,1,\ldots,n-1\}` and `m` **physical edges**. In implementation, every edge occurrence has a **unique ID**, even when two edges join the same pair of vertices.

### 2.1. Undirected Graphs

An undirected edge `\{u,v\}` can be traversed in either direction. If two distinct physical edges both join `u` and `v`, **both edges** must be used once; they are never merged because they share endpoints.

The **degree of vertex** `deg(u)` is the number of edge endpoints attached to `u`, counted by multiplicity:

- Edge `\{u,v\}` with `u\ne v` adds `1` to `deg(u)` and `1` to `deg(v)`.
- A **self-loop** `\{u,u\}` contributes **2** to `deg(u)`, even though it is **one physical edge**.
- Two parallel edges `\{u,v\}` contribute `2` total to each endpoint's degree.

Handshaking lemma:

\[
\sum_{u\in V}\deg(u)=2m.
\]

Therefore, the number of odd-degree vertices is always **even**.

### 2.2. Directed Graphs

A directed edge `u\to v` may be traversed only from `u` to `v`. We define:

- `outDegree(u)`: number of edges leaving **from** `u`.
- `inDegree(u)`: number of edges entering **into** `u`.
- A self-loop `u\to u` adds **1 to `inDegree`** and **1 to `outDegree`** of `u`.

Across the entire graph:

\[
\sum_{u\in V}outDegree(u)
=\sum_{u\in V}inDegree(u)=m.
\]

Unlike undirected graphs, checking odd/even parity does not suffice. What matters is the **directed degree balance**:

\[
\Delta(u)=outDegree(u)-inDegree(u).
\]

Every edge leaves the total balance across the graph unchanged, so:

\[
\sum_{u\in V}\Delta(u)=0.
\]

### 2.3. Isolated Vertices

A vertex **isolated with respect to Euler edges** satisfies:

- In undirected graphs: `deg(u)=0`.
- In directed graphs: `inDegree(u)+outDegree(u)=0`.

When `m>0`, isolated vertices **do not need to appear on the walk**, since they have no edges to traverse. When checking connectivity for Euler, we require only that **vertices with at least one edge** belong to the appropriate connected component.

For example, a graph with cycle `0--1--2--0` and isolated vertex `3` still has Euler circuit `0,1,2,0`. Requiring all of `V` to be connected and rejecting because `3` is unreachable produces a **false negative**.

### 2.4. Graphs with No Edges

When `m=0`, there are no edges to consume. By **this lesson and sample code convention**:

- If `n>0`, the trivial Euler walk **`[0]`** exists (length `0` edges), which is also a trivial closed circuit.
- If `n=0`, use the **empty vertex list `[]`** for the empty walk and return `exists=true` per API convention.
- Do not attempt to launch BFS/DFS from a nonexistent vertex.

Some problem specs require a "circuit" to contain **at least one edge**. In that case adjust the `m=0` policy to match the spec; the conditions and proofs below focus on `m>0`.

## 3. Undirected Graphs: Necessary and Sufficient Conditions for Euler

Consider a finite **undirected multigraph**, possibly with parallel edges and self-loops, with `m>0`.

Let `V_+=\{u\mid deg(u)>0\}`. Consider the subgraph induced on `V_+` together with all incident edges.

### Undirected Theorem

An **Euler circuit** exists **if and only if**:

1. All vertices in `V_+` lie in **one connected component**.
2. **Every** vertex has **even** degree.

An **open Euler trail** exists **if and only if**:

1. All vertices in `V_+` lie in **one connected component**.
2. There are **exactly 2 odd-degree vertices**. The walk must start at one odd vertex and end at the other.

Corollary when asking simply whether **an Euler trail (open or closed) exists**:

\[
\boxed{\text{Connected on }V_+
\quad\land\quad
\#\{u:\deg(u)\text{ odd}\}\in\{0,2\}.}
\]

| Odd-degree vertex count | Connected on edge-bearing vertices? | Conclusion |
|---:|---|---|
| 0 | Yes | **Euler circuit** exists |
| 2 | Yes | **Open Euler trail** from first odd vertex to second |
| 4, 6, ... | Any | **No** Euler trail |
| 0 or 2 | No | **No** Euler trail covering all edges |

### 3.1. Why Must Every Intermediate Vertex Have Even Degree?

In a walk using every edge once, each arrival at an **intermediate vertex** via an unused edge must be paired with a departure via **another edge**. Edges incident to an intermediate vertex thus pair up into **in–out pairs**, making the total incident degree **even**.

If start and end differ:

- At the start vertex, one initial **departure** has no preceding **arrival**, giving odd degree.
- At the end vertex, one final **arrival** has no subsequent **departure**, giving odd degree.
- Every other vertex has even degree.

If the walk is closed, start and end coincide; every arrival pairs with a departure, so **every vertex has even degree**.

A self-loop attaches to the same vertex twice, contributing **2** without changing parity. It must still be traversed exactly **once** by edge ID.

### 3.2. Why Must Edge-Bearing Vertices Be Connected?

A walk is a continuous sequence. If it uses **every edge**, every vertex incident to an edge appears in the walk, and from any position in the walk one can travel along edges (ignoring direction, as the graph is undirected) to every other position. Thus all edge-bearing vertices must be mutually connected.

Degree conditions **alone** cannot guarantee this.

**Counterexample:** two disconnected triangles:

```text
Component A: 0--1, 1--2, 2--0
Component B: 3--4, 4--5, 5--3

Every vertex has degree 2 (even).
Yet no edge connects the two triangles.
No single walk can use all 6 edges.
```

### 3.3. Why Are These Conditions Also Sufficient?

Case where **all degrees are even** and edge-bearing vertices are connected:

1. Start at a vertex with unused edges.
2. Whenever arriving at a vertex other than the start via an unused edge, the remaining unused incident degree still allows exiting, until closing back at the start.
3. Thus we can walk until returning to the start, producing a cycle of unused edges.
4. If unused edges remain, connectivity on edge-bearing vertices guarantees some vertex on the constructed cycle still has unused edges; build an extra cycle there and **splice** it into the existing cycle.
5. Repeat until no edges remain.

This is the idea behind **Hierholzer's algorithm**: building and splicing sub-cycles; the stack implementation achieves the same result without explicit list splicing.

When there are **exactly two odd vertices `s,t`**, imagine **adding a temporary edge** joining `s` and `t`. Both vertices turn from odd to even while connectivity remains. An Euler circuit exists in the augmented graph. **Removing the temporary edge** and opening the circuit at that spot yields an Euler trail from `s` to `t` in the original graph.

Hence degree and connectivity conditions are **necessary and sufficient**, not merely a heuristic.

## 4. Undirected Examples: Same Degrees, Different Conclusions

### 4.1. Open Euler Path

```text
Edges: 0--1, 1--2

deg(0)=1 (odd)
deg(1)=2 (even)
deg(2)=1 (odd)

Edge-bearing vertices lie in one component.
Open Euler trail: [0, 1, 2].
```

Starting at `1` cannot build **an open Euler trail covering all edges**: taking one edge to `0` or `2` leaves you unable to reach the remaining edge without repeating. With two odd vertices, pick **one of the two odd vertices** as the start.

### 4.2. Euler Circuit with an Isolated Vertex

```text
n=4
Edges: 0--1, 1--2, 2--0
Vertex 3 is isolated.

deg = [2,2,2,0]
Connected on {0,1,2}: true.
Euler circuit: [0,1,2,0].
```

Do not require BFS to visit vertex `3`.

### 4.3. Exactly Four Odd Vertices

```text
Edges: 0--1, 0--2, 0--3

deg = [3,1,1,1]
Four odd vertices -> no Euler trail.
```

The graph is connected yet still **fails** because degree conditions fail.

### 4.4. Parallel Edges and Self-Loop

```text
n=2
ID 0: self-loop 0--0
ID 1: edge 0--1
ID 2: edge 0--1 (parallel to ID 1)

deg(0)=2+1+1=4
deg(1)=1+1=2

Euler circuit: 0 -> 0 -> 1 -> 0
Uses edge ID 0, ID 1, ID 2 in turn.
```

Storing only a `Set<Integer>` of neighbors of `0` merges the two `0--1` edges into one, breaking **edge count**, **degrees**, and single-use edge tracking.

## 5. Directed Graphs: Checking In-Degree and Out-Degree

In directed graphs, every edge `u\to v` must be traversed **in its exact direction**. Therefore, besides connectivity, we must check the balance of **arrivals and departures** at each vertex.

Define:

\[
\Delta(u)=outDegree(u)-inDegree(u).
\]

### Directed Theorem for `m>0`

An **Euler circuit** exists **if and only if**:

1. All vertices with `inDegree(u)+outDegree(u)>0` belong to one component when **ignoring edge directions** (called **weakly connected** on the edge-bearing subgraph).
2. For **every** vertex: `inDegree(u)=outDegree(u)`, i.e., `\Delta(u)=0`.

An **open Euler trail** from `s` to `t` exists **if and only if**:

1. Edge-bearing vertices are **weakly connected**.
2. Exactly **one** vertex `s` has `\Delta(s)=+1` (start).
3. Exactly **one** vertex `t` has `\Delta(t)=-1` (end).
4. Every remaining vertex has `\Delta(u)=0`.

In compact form, for a directed graph with `m>0`:

\[
\boxed{
\text{weakly connected on edge-bearing vertices}
\;\land\;
\begin{cases}
\Delta(u)=0\ \forall u,&\text{Euler circuit};\\
\Delta(s)=1,\ \Delta(t)=-1,\ \Delta(u)=0\text{ for }u\notin\{s,t\},&
\text{open Euler trail}.
\end{cases}
}
\]

**This condition does not require the whole graph to be strongly connected upfront.** In particular, an **open** Euler trail like `0\to1\to2` is completely valid even though no path returns from `2` to `0`.

### 5.1. Why Exactly +1 / -1 Imbalance?

Along a directed walk, each entry to an intermediate vertex via an **incoming** edge must be matched by a departure via an **outgoing** edge. Thus arrivals and departures match at every intermediate vertex.

For an open walk from `s` to `t`:

- At `s`, there is one initial departure without a prior arrival: `outDegree(s)=inDegree(s)+1`.
- At `t`, there is one final arrival without a subsequent departure: `inDegree(t)=outDegree(t)+1`.
- At all other vertices: `inDegree=outDegree`.

If the walk is closed, every arrival pairs with a departure, so all vertices balance.

**Self-loop `u\to u`** increments both `inDegree(u)` and `outDegree(u)` by one, leaving `\Delta(u)` unchanged.

### 5.2. What Does Weak Connectivity Mean?

Temporarily drop directions on every edge `u\to v`, treating it as an undirected edge `u--v`, and run BFS/DFS from any vertex with at least one edge.

Verify simply that **every vertex with `in+out>0`** was visited. Vertices with `in+out=0` are ignored.

**Important:** "weak connectivity" **alone** is not enough. It must hold **simultaneously** with the degree-balance conditions. Yet once those degree-balance conditions hold, weak connectivity on edge-bearing vertices is sufficient; no separate strong-connectivity check is needed for open trails.

### 5.3. Why Is Balance + Weak Connectivity Sufficient for a Circuit?

Consider a directed graph with `in=out` at every vertex and weak connectivity across all edge-bearing vertices.

Partitioning edge-bearing vertices into **strongly connected components (SCCs)** yields a condensation **DAG**. Suppose for contradiction there were more than one SCC. By weak connectivity, there would exist a source SCC with no incoming inter-SCC edges and at least one outgoing inter-SCC edge.

Summing `outDegree-inDegree` across all vertices in that source SCC: internal edges cancel out, external incoming edges total `0`, and external outgoing edges are positive. The total balance would be **positive**, contradicting `in=out` at every vertex.

Hence there cannot be multiple edge-bearing SCCs; all edge-bearing vertices actually lie in a single SCC. With balanced degrees and directed reachability established, Hierholzer constructs an **Euler circuit**.

This proof explains why an **undirected BFS/DFS checking weak connectivity** is sufficient **after** verifying degree balance. Never skip the degree-balance check.

### 5.4. Why Is One Start/End Pair Also Sufficient?

Suppose there is one `s` with `\Delta(s)=+1`, one `t` with `\Delta(t)=-1`, all other vertices balanced, and edge-bearing vertices weakly connected.

Add a **temporary directed edge `t\to s`**. Then:

- `outDegree(t)` increases by `1`, changing `\Delta(t)` from `-1` to `0`.
- `inDegree(s)` increases by `1`, changing `\Delta(s)` from `+1` to `0`.
- Other vertices are unchanged.
- Weak connectivity still holds.

By the balanced-case proof, the augmented graph has an **Euler circuit**. Removing the temporary edge `t\to s` and opening the circuit at that cut yields an **Euler trail from `s` to `t`** using every original edge once.

This is a structural proof of sufficiency, not merely "running Hierholzer and hoping it looks right."

## 6. Directed Examples and Easy-to-Confuse Cases

### 6.1. Directed Euler Circuit

```text
Edges: 0->1, 1->2, 2->0

in    = [1,1,1]
out   = [1,1,1]
Delta = [0,0,0]

Graph is weakly connected on {0,1,2}.
Euler circuit: [0,1,2,0].
```

### 6.2. Open Euler Trail Without Strong Connectivity

```text
Edges: 0->1, 1->2

Delta(0)=+1
Delta(1)=0
Delta(2)=-1

Weakly connected: true.
Open Euler trail: [0,1,2].
```

There is no path `2\to0`, yet that **does not prevent** an open Euler trail from `0` to `2`.

### 6.3. Two Disconnected Edge-Bearing Components

```text
Edges: 0->1, 1->0, 2->3, 3->2

Every vertex has in=out=1.
Yet {0,1} and {2,3} are two separate weak components.
No single Euler trail can use all four edges.
```

Just like undirected graphs, **checking degrees alone** is insufficient.

### 6.4. Wrong Degree Imbalance

```text
Edges: 0->1, 0->2

Delta(0)=+2
Delta(1)=-1
Delta(2)=-1

Graph is weakly connected.
Yet a vertex has imbalance +2, so no Euler trail exists.
```

You cannot start at `0` and traverse both outgoing edges without a way to return to `0` between departures.

### 6.5. Parallel Edges and Self-Loop

```text
Edges with ID:
0: 0->0
1: 0->1
2: 1->0

in(0)=2, out(0)=2
in(1)=1, out(1)=1

Euler circuit: [0,0,1,0].
```

If there are two parallel edges `0\to1`, they increment `outDegree(0)` and `inDegree(1)` **twice**, and must be traversed twice.

## 7. Pre-Construction Summary Table

| Criterion | Undirected | Directed |
|---|---|---|
| Degree measure | `deg(u)`, self-loop counts **2** | `inDegree(u)` and `outDegree(u)`, self-loop adds **1 to each** |
| Euler circuit | **0 odd-degree vertices** | `in=out` at every vertex |
| Open Euler trail | **2 odd-degree vertices** | **1 vertex `out-in=+1`**, **1 vertex `out-in=-1`**, rest `0` |
| Valid start when open | Either of the two odd vertices | The `+1` vertex |
| Valid end when open | The other odd vertex | The `-1` vertex |
| Connectivity | Undirected connected on `deg>0` vertices | **Weakly connected** on `in+out>0` vertices, given degree check passes |
| Isolated vertices | Not required on walk if `m>0` | Not required on walk if `m>0` |
| Physical edges | Never merge parallel edges; track edge IDs | Never merge parallel edges; track edge IDs |
| Path construction after checks | Hierholzer | Hierholzer following **edge direction** |

**Recommended workflow:**

1. Read and validate `n`, edge list, and vertex index bounds.
2. Compute degrees, obeying self-loop and parallel-edge rules.
3. If `m=0`, handle separately per problem convention.
4. Check the Euler **degree pattern** (0/2 odd vertices, or 0 or 1 `+1/-1` pair).
5. Determine a valid start vertex.
6. Check connectivity **only over edge-bearing vertices**.
7. Only when both condition groups pass, run **Hierholzer**.
8. Verify the walk consumed `m` edges, has vertex length `m+1`, and matches required endpoints.

If any precondition fails, return **does not exist** instead of trying to build a route and guessing why it failed.

## 8. Hierholzer: Building the Route Using a Stack and Edge IDs

Once existence checks pass, **Hierholzer's algorithm** builds the Euler trail/circuit in **`O(V+E)`** by following unused edges and backtracking when stuck.

Rather than splicing sub-cycles with complex structures, use an **active-path vertex stack**:

```text
stack.push(start)

while stack is not empty:
    u = stack.top()

    find an unused-ID edge valid to traverse from u

    if an unused edge u->v or u--v exists:
        mark edge ID used
        stack.push(v)
    else:
        reversedPath.add(stack.pop())

reverse reversedPath to get the true Euler walk
```

At the step "no unused edges remain from `u`," vertex `u` is appended to **exit order**. Reversing the completed list yields the forward walk.

### 8.1. Why Track Edge IDs?

An undirected edge `\{u,v\}` is normally stored **twice in adjacency lists**: once at `u` and once at `v`. Both entries must carry **the exact same ID**. When crossing from one side, set `used[id]=true` so scanning from the other side skips that edge.

For two **parallel edges**, each carries a **distinct ID**; collapsing them by endpoint pair drops edges from the route.

For a self-loop `u--u`, the same ID may appear **twice in `u`'s own adjacency list** (since both endpoints sit at `u`). Flag `used[id]` ensures the self-loop is traversed **only once**, despite two adjacency entries.

### 8.2. Directed Graphs: Add Edges Only to Outgoing Adjacency

For directed edge `u\to v`:

- Add ID to **outgoing list `adj[u]`**.
- When standing at `u`, only move to `v`.
- **Do not** add a reverse arc to `adj[v]` for the route builder.
- You may add bidirectional links to a **separate `weakNeighbors`** structure solely for BFS/DFS weak-connectivity checking.

Confusing those two adjacency lists lets Hierholzer traverse edges **backward**, generating invalid walks even when degrees pass.

### 8.3. Cursor to Avoid Rescanning Edges

Scanning a vertex's adjacency list from index 0 on every visit checks previously used edges repeatedly, degrading performance.

Maintain `cursor[u]` tracking the next unread position in `adj[u]`. Advance the cursor past already-used IDs. Each adjacency entry is inspected at most once.

- Undirected: roughly **`2m` adjacency entries** (self-loops may appear twice).
- Directed: exactly **`m` outgoing entries**.
- Total cursor advances and stack operations take **`O(V+E)`**.

### 8.4. Never Just Trust a Route That "Looks Right"

Running Hierholzer from an arbitrary vertex on a non-Eulerian graph can output a walk covering **part** of the edges. Omitting connectivity checks and edge-count checks lets a program return an incomplete walk covering only part of the graph.

Therefore after construction, for `m>0`, minimally check:

- `usedEdges==m`.
- `path.size()==m+1`.
- `path[0]==start`.
- `path[m]==start` for circuits, or `path[m]==end` for open trails.

Thorough verification also matches **each consecutive step to an unused physical edge ID**, confirming correct direction and no duplicate usage.

## 9. Complete Java 17+ Program: Check Preconditions Before Running Hierholzer

The program below provides two independent APIs:

- `undirectedEuler(n,edges)`: for **undirected** multigraphs with self-loops/parallel edges.
- `directedEuler(n,edges)`: for **directed** multigraphs with self-loops/parallel edges.

Both return:

```text
Result(
    exists,   // does an Euler trail (open or closed) exist?
    circuit,  // if exists=true, is the walk closed?
    path,     // vertex list; for m>0, exactly m+1 vertices
    reason    // "ok", "no edges", or precondition failure reason
)
```

If none exists, returns `exists=false`, `circuit=false`, and `path=[]`. With no edges, uses the convention from Section 2.4.

The program:

1. **Validates** vertex indices; throws `IllegalArgumentException` on invalid bounds.
2. Computes degrees and builds adjacency lists with **edge IDs**.
3. Checks degree pattern, then weak/undirected connectivity across edge-bearing vertices.
4. When valid, selects `start` and calls a shared Hierholzer routine (differing only in how the opposite endpoint is read).
5. Verifies used edge count, length, and endpoints.
6. Never mutates input edge lists and never attempts route generation when preconditions fail.

**Filename:** `EulerPreconditionsDemo.java`.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public final class EulerPreconditionsDemo {
    private EulerPreconditionsDemo() {
    }

    // For undirected graphs, from/to are simply the two endpoints.
    // For directed graphs, from -> to is the required direction.
    public record Edge(int from, int to) {
    }

    public record Result(
            boolean exists,
            boolean circuit,
            List<Integer> path,
            String reason) {
        public Result {
            path = List.copyOf(path);
        }
    }

    private static void checkInput(int n, List<Edge> edges) {
        Objects.requireNonNull(edges, "edges");
        if (n < 0) {
            throw new IllegalArgumentException(
                "number of vertices must be nonnegative"
            );
        }
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException(
                    "edge endpoint is out of range"
                );
            }
        }
    }

    private static List<List<Integer>> emptyAdj(int n) {
        List<List<Integer>> result = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            result.add(new ArrayList<>());
        }
        return result;
    }

    // BFS ignores isolated vertices; degree is deg (undirected)
    // or in+out (directed). Weak edges are UNDIRECTED.
    private static boolean connectedOnEdges(
            int[] degree,
            List<List<Integer>> weak, int start) {
        boolean[] seen = new boolean[degree.length];
        Deque<Integer> queue = new ArrayDeque<>();
        seen[start] = true;
        queue.addLast(start);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : weak.get(u)) {
                if (!seen[v]) {
                    seen[v] = true;
                    queue.addLast(v);
                }
            }
        }

        for (int u = 0; u < degree.length; u++) {
            if (degree[u] > 0 && !seen[u]) {
                return false;
            }
        }
        return true;
    }

    // Each ID is exactly ONE physical edge.
    // undirected=true: traversable in either direction.
    // undirected=false: must traverse from[id] -> to[id].
    private static List<Integer> hierholzer(
            int n, int[] from, int[] to,
            List<List<Integer>> adj,
            boolean undirected, int start) {
        boolean[] used = new boolean[from.length];
        int[] cursor = new int[n];
        int usedEdges = 0;

        Deque<Integer> stack = new ArrayDeque<>();
        List<Integer> reversed = new ArrayList<>();
        stack.push(start);

        while (!stack.isEmpty()) {
            int u = stack.peek();
            List<Integer> ids = adj.get(u);

            while (cursor[u] < ids.size()
                    && used[ids.get(cursor[u])]) {
                cursor[u]++;
            }

            if (cursor[u] == ids.size()) {
                reversed.add(stack.pop());
            } else {
                int edgeId = ids.get(cursor[u]++);
                if (used[edgeId]) {
                    continue;
                }

                used[edgeId] = true;
                usedEdges++;

                int v = undirected
                    ? (from[edgeId] == u
                        ? to[edgeId] : from[edgeId])
                    : to[edgeId];
                stack.push(v);
            }
        }

        Collections.reverse(reversed);
        if (usedEdges != from.length
                || reversed.size() != from.length + 1) {
            throw new IllegalStateException(
                "Euler prerequisites were not sufficient"
            );
        }
        return List.copyOf(reversed);
    }

    public static Result undirectedEuler(
            int n, List<Edge> edges) {
        checkInput(n, edges);
        if (edges.isEmpty()) {
            return new Result(
                true, true, n == 0 ? List.of() : List.of(0),
                "no edges"
            );
        }

        int m = edges.size();
        int[] from = new int[m];
        int[] to = new int[m];
        int[] degree = new int[n];
        List<List<Integer>> adj = emptyAdj(n);
        List<List<Integer>> weak = emptyAdj(n);

        for (int id = 0; id < m; id++) {
            Edge e = edges.get(id);
            int u = e.from(), v = e.to();
            from[id] = u;
            to[id] = v;

            degree[u]++;
            degree[v]++; // Self-loop u==v increments degree by 2.

            adj.get(u).add(id);
            adj.get(v).add(id); // Same ID for both endpoints.

            weak.get(u).add(v);
            weak.get(v).add(u);
        }

        int oddCount = 0;
        int firstOdd = -1;
        int secondOdd = -1;
        int firstIncident = -1;

        for (int u = 0; u < n; u++) {
            if (degree[u] > 0 && firstIncident == -1) {
                firstIncident = u;
            }
            if ((degree[u] & 1) != 0) {
                oddCount++;
                if (firstOdd == -1) {
                    firstOdd = u;
                } else if (secondOdd == -1) {
                    secondOdd = u;
                }
            }
        }

        if (oddCount != 0 && oddCount != 2) {
            return new Result(
                false, false, List.of(),
                "odd degree count=" + oddCount
            );
        }

        boolean circuit = oddCount == 0;
        int start = circuit ? firstIncident : firstOdd;
        int end = circuit ? start : secondOdd;

        if (!connectedOnEdges(degree, weak, start)) {
            return new Result(
                false, false, List.of(),
                "non-isolated vertices disconnected"
            );
        }

        List<Integer> path = hierholzer(
            n, from, to, adj, true, start
        );
        if (path.get(0) != start
                || path.get(path.size() - 1) != end) {
            throw new IllegalStateException(
                "Euler endpoint invariant failed"
            );
        }
        return new Result(true, circuit, path, "ok");
    }

    public static Result directedEuler(
            int n, List<Edge> edges) {
        checkInput(n, edges);
        if (edges.isEmpty()) {
            return new Result(
                true, true, n == 0 ? List.of() : List.of(0),
                "no edges"
            );
        }

        int m = edges.size();
        int[] from = new int[m];
        int[] to = new int[m];
        int[] in = new int[n];
        int[] out = new int[n];
        int[] totalDegree = new int[n];
        List<List<Integer>> outgoing = emptyAdj(n);
        List<List<Integer>> weak = emptyAdj(n);

        for (int id = 0; id < m; id++) {
            Edge e = edges.get(id);
            int u = e.from(), v = e.to();
            from[id] = u;
            to[id] = v;

            out[u]++;
            in[v]++;
            totalDegree[u]++;
            totalDegree[v]++;

            outgoing.get(u).add(id); // Do NOT add reverse arc.
            weak.get(u).add(v);
            weak.get(v).add(u);
        }

        int plusCount = 0;
        int minusCount = 0;
        int start = -1;
        int end = -1;
        int firstOutgoing = -1;
        boolean badDelta = false;

        for (int u = 0; u < n; u++) {
            if (out[u] > 0 && firstOutgoing == -1) {
                firstOutgoing = u;
            }
            int delta = out[u] - in[u];
            if (delta == 1) {
                plusCount++;
                start = u;
            } else if (delta == -1) {
                minusCount++;
                end = u;
            } else if (delta != 0) {
                badDelta = true;
            }
        }

        boolean circuit = !badDelta
            && plusCount == 0 && minusCount == 0;
        boolean open = !badDelta
            && plusCount == 1 && minusCount == 1;

        if (!circuit && !open) {
            return new Result(
                false, false, List.of(),
                "in/out degree imbalance"
            );
        }

        if (circuit) {
            start = firstOutgoing;
            end = start;
        }
        if (!connectedOnEdges(totalDegree, weak, start)) {
            return new Result(
                false, false, List.of(),
                "non-isolated vertices disconnected"
            );
        }

        List<Integer> path = hierholzer(
            n, from, to, outgoing, false, start
        );
        if (path.get(0) != start
                || path.get(path.size() - 1) != end) {
            throw new IllegalStateException(
                "Euler endpoint invariant failed"
            );
        }
        return new Result(true, circuit, path, "ok");
    }

    private static void show(String label, Result result) {
        System.out.println(
            label
            + ": exists=" + result.exists()
            + " circuit=" + result.circuit()
            + " path=" + result.path()
            + " reason=" + result.reason()
        );
    }

    public static void main(String[] args) {
        show("U triangle", undirectedEuler(
            3, List.of(
                new Edge(0, 1), new Edge(1, 2),
                new Edge(2, 0)
            )
        ));
        show("U open", undirectedEuler(
            3, List.of(
                new Edge(0, 1), new Edge(1, 2)
            )
        ));
        show("U loop parallel", undirectedEuler(
            2, List.of(
                new Edge(0, 0), new Edge(0, 1),
                new Edge(0, 1)
            )
        ));
        show("U isolated vertex", undirectedEuler(
            4, List.of(
                new Edge(0, 1), new Edge(1, 2),
                new Edge(2, 0)
            )
        ));
        show("U disconnected", undirectedEuler(
            6, List.of(
                new Edge(0, 1), new Edge(1, 2),
                new Edge(2, 0), new Edge(3, 4),
                new Edge(4, 5), new Edge(5, 3)
            )
        ));
        show("U four odd", undirectedEuler(
            4, List.of(
                new Edge(0, 1), new Edge(0, 2),
                new Edge(0, 3)
            )
        ));
        show("D triangle", directedEuler(
            3, List.of(
                new Edge(0, 1), new Edge(1, 2),
                new Edge(2, 0)
            )
        ));
        show("D open", directedEuler(
            3, List.of(
                new Edge(0, 1), new Edge(1, 2),
                new Edge(2, 1)
            )
        ));
        show("D loop parallel", directedEuler(
            2, List.of(
                new Edge(0, 0), new Edge(0, 1),
                new Edge(1, 0)
            )
        ));
        show("D disconnected", directedEuler(
            4, List.of(
                new Edge(0, 1), new Edge(1, 0),
                new Edge(2, 3), new Edge(3, 2)
            )
        ));
        show("D bad degree", directedEuler(
            3, List.of(
                new Edge(0, 1), new Edge(0, 2)
            )
        ));
        show("D DAG open", directedEuler(
            3, List.of(
                new Edge(0, 1), new Edge(1, 2)
            )
        ));
        show("U no edges", undirectedEuler(
            3, List.of()
        ));
        show("D zero vertices", directedEuler(
            0, List.of()
        ));

        boolean rejected = false;
        try {
            undirectedEuler(
                3, List.of(new Edge(0, 3))
            );
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Invalid endpoint rejected: " + rejected);
    }
}
```

Save in UTF-8, compile, and run with **JDK 17 or later**:

```bash
javac -encoding UTF-8 EulerPreconditionsDemo.java
java EulerPreconditionsDemo
```

**Expected output** (deterministic path for the listed edge ID order):

```text
U triangle: exists=true circuit=true path=[0, 1, 2, 0] reason=ok
U open: exists=true circuit=false path=[0, 1, 2] reason=ok
U loop parallel: exists=true circuit=true path=[0, 0, 1, 0] reason=ok
U isolated vertex: exists=true circuit=true path=[0, 1, 2, 0] reason=ok
U disconnected: exists=false circuit=false path=[] reason=non-isolated vertices disconnected
U four odd: exists=false circuit=false path=[] reason=odd degree count=4
D triangle: exists=true circuit=true path=[0, 1, 2, 0] reason=ok
D open: exists=true circuit=false path=[0, 1, 2, 1] reason=ok
D loop parallel: exists=true circuit=true path=[0, 0, 1, 0] reason=ok
D disconnected: exists=false circuit=false path=[] reason=non-isolated vertices disconnected
D bad degree: exists=false circuit=false path=[] reason=in/out degree imbalance
D DAG open: exists=true circuit=false path=[0, 1, 2] reason=ok
U no edges: exists=true circuit=true path=[0] reason=no edges
D zero vertices: exists=true circuit=true path=[] reason=no edges
Invalid endpoint rejected: true
```

### Explaining Notable Output Lines

- **`U triangle`:** all degrees even and edge-bearing vertices connected, so an Euler circuit exists.
- **`U open`:** two odd vertices `0,2`, so `0` is chosen as start and `2` as end.
- **`U loop parallel`:** self-loop contributes `2` to degree; two parallel edges get distinct IDs. Route `0,0,1,0` uses all **three physical edges**.
- **`U isolated vertex`:** vertex `3` has no edges and does not prevent traversing all three edges of the triangle.
- **`U disconnected`:** all degrees are even yet there are two edge-bearing components, so no full-graph Euler route exists.
- **`D open`:** `0` has `out-in=+1`, `1` has `-1`, and `2` is balanced; route `0,1,2,1` uses all three edges in direction.
- **`D loop parallel`:** self-loop counts toward both `in` and `out` and is traversed once.
- **`D disconnected`:** degree balance passes, weak connectivity fails.
- **`D bad degree`:** vertex `0` has imbalance `+2`, so no Euler walk is possible.
- **`D DAG open`:** only path `0\to1\to2` exists; though not strongly connected, an open Euler trail still exists.
- **`No edges`:** obeys the empty-walk convention stated earlier, independent of isolated vertex connectivity.

### Why Does the Code Use `List<Edge>` Instead of an Adjacency Matrix?

Each item in `List<Edge>` has its **list index as its ID**. Two parallel edges are **two distinct elements**, receiving two separate IDs and separate usage flags. A self-loop item is likewise **one unique edge**.

A boolean adjacency matrix only records "edge present/absent between two vertices," losing parallel-edge counts. Handling multigraphs with a matrix requires storing **edge counts** and managing usage counters carefully.

### Why Check Preconditions Before Constructing?

In `undirectedEuler`, the code returns early if odd count differs from `0` and `2`, or if edge-bearing vertices are disconnected. In `directedEuler`, it returns early if degree imbalances fail either valid pattern, or if edge-bearing vertices are not weakly connected.

Only once **existence is proven** by theorem does the code invoke `hierholzer`. Checking `usedEdges==m` and `path.size()==m+1` at the end is a **safety net against implementation bugs**, not a substitute for precondition proofs.

## 10. Proof That Hierholzer Builds a Valid Route After Preconditions Pass

Two parts are needed: **no edge is reused** and **every edge is consumed in one valid walk**.

### 10.1. Each Physical Edge Is Used at Most Once

Upon picking edge ID `id`, the code immediately sets `used[id]=true`. Any later adjacency entry sharing that ID is skipped.

Therefore:

- An undirected edge appearing twice in adjacency lists is still crossed once.
- Parallel edges are traversed independently because their IDs differ.
- A self-loop is never traversed twice merely because its ID appears twice in one vertex's list.

Because every stack advance marks an unused ID, no two steps ever consume the same edge.

### 10.2. Why Are All Edges Consumed?

In an undirected graph with all even degrees and edge-bearing connectivity, entering any vertex along an active branch guarantees paired edges let us continue until closing a cycle; if edges remain elsewhere, connectivity ensures some vertex on the existing cycle network connects to the remaining edges. Hierholzer's stack simulates this splicing: a vertex enters `reversed` only once no unused incident edges remain.

With two odd vertices, start at one odd vertex; the proof reduces via **adding a temporary edge between the two odd vertices**, creating the all-even case, and then removing the temporary edge. For directed graphs, the analogous reduction adds a **temporary arc from end back to start**, balancing `in/out`.

Because degree and connectivity preconditions prove an Euler trail exists, Hierholzer's stack consumes every edge. If an implementation ever stops short, that indicates a **bug in degree counting, connectivity, IDs, direction, or cursor state**.

### 10.3. Why Does Reversing `reversed` Yield a Valid Walk?

Whenever `u` on top of the stack **runs out of unused edges**, it is appended to the temporary list. Deeper walks finish earlier; completion order is the **reverse** of the final Euler trail.

Reversing `reversed` aligns consecutive pairs with edges popped from the stack and splices side cycles into exact positions according to completion order. This directly corresponds to splicing sub-tours as encountered.

In code, consumed edge count and route length are checked:

\[
|\text{path}|=m+1.
\]

For `m>0`, a walk of `m` edge steps must record `m+1` vertices (including start and end). Paired with edge-ID flags and Hierholzer's invariant, this provides a strong consistency check.

### 10.4. Endpoints and Closure

- Undirected, `0` odd vertices: starts and ends at the same edge-bearing vertex.
- Undirected, `2` odd vertices: starts at one odd vertex, ends at the other.
- Directed, all `in=out`: closed walk, start and end coincide.
- Directed, one `+1` and one `-1`: starts at `+1`, ends at `-1`.

The program chooses `start` from these rules before construction and rechecks endpoints afterward. If a problem demands **a specific start vertex given in input**, verify that requested start matches a valid starting rule rather than blindly picking the smallest nonzero-degree vertex.

## 11. Distinguishing Existence Checks from Printing One Specific Euler Trail

A single graph can have **many** distinct Euler trails. Adjacency order determines which route Hierholzer produces. A solution should never assume uniqueness if the problem only asks for "any Euler trail."

Undirected triangle example:

```text
0->1->2->0
0->2->1->0
```

Both are valid walks over the same three physical edges; without a fixed starting direction, both are correct.

Similarly, with parallel edges, the **vertex sequence** may look identical while the **edge ID order** differs. If a problem asks to output **edge IDs** or exact edge order, recording only vertices cannot distinguish parallel edges. Modify `hierholzer` to store **the chosen edge ID** on each stack frame and collect IDs in matching finish order.

### Checking Zero-Edge vs. Nonzero-Edge Inputs

- If `m>0`, the route must start at an edge-bearing vertex (never an isolated vertex).
- If `m=0`, depending on problem rules, return any vertex, an empty walk, or report "no non-trivial circuit."
- If `n=0,m>0`, input is invalid since no valid edge can exist; throw an index error.
- If `n=0,m=0`, avoid accessing `adj[0]` or setting `start=0` when vertex `0` does not exist.

### Directed Graphs and Circuit Requirements

If a problem asks strictly **whether an Euler circuit exists**, the `+1` and `-1` case **fails** even though an open Euler trail exists. When designing APIs or answering exams, never return the same boolean for both queries without distinguishing path type.

In our program, `result.exists()` means **an open or closed trail exists**, while `result.circuit()` specifies whether it is closed.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking degrees without checking connectivity | Two disconnected even/balanced cycles pass yet have no single trail | Check connectivity across all **edge-bearing** vertices |
| Requiring all vertices, including isolated ones, to be connected | Falsely rejects valid Eulerian graphs with isolated vertices | Check only `deg>0` or `in+out>0` |
| Counting an undirected self-loop as degree `1` | Breaks degree parity | Self-loop `u--u` adds **2** to `deg(u)` |
| Counting a directed self-loop only in `in` or only in `out` | Creates false degree imbalance | Self-loop increments both `in` and `out` by `1` |
| Merging parallel edges by endpoint pair | Drops edges and alters degrees | Assign **one ID per physical edge** |
| Confusing Euler with Hamilton | Checks wrong target ("every edge" vs. "every vertex") | Read traversal requirement carefully |
| Undirected with 2 odd vertices yet starting at an even vertex | Gets stuck before consuming all edges | Start at one of the two odd vertices |
| Directed checking only even total degree | Fails to balance arrivals/departures | Check `out-in` at every vertex |
| Directed having one `+1` without exactly one `-1` | Invalid degree pattern | Require **exactly one `+1/-1` pair** |
| Directed requiring strong connectivity for open trails | Falsely rejects `0\to1\to2` | Check **weak connectivity + degree balance** |
| Directed checking weak connectivity without degrees | Accepts non-Eulerian graphs | Both checks are mandatory together |
| Building directed graph with bidirectional adjacency | Traverses arcs backward | Separate **outgoing** adjacency and **weak** adjacency |
| Adding two entries for a self-loop without `used[edgeId]` | Traverses the same loop twice | Track usage by physical edge ID |
| Rescanning adjacency lists from index 0 every visit | Repeatedly checks used edges, slow | Use `cursor[u]` |
| Omitting `path.size()==m+1` check | May return a route covering one component | Compare consumed edges and route length |
| Thinking length check alone proves edge directions | Could still cross backward arcs | Verify adjacency construction and ID/direction |
| Enforcing one fixed route when any Euler trail is valid | Rejects valid alternative trails | Accept any trail using each edge once |
| Forgetting `m=0` case | No start vertex, array bounds crash | Define explicit convention for trivial walks |
| Returning a circuit when only an open trail exists | Violates closed-endpoint requirement | Distinguish `exists` and `circuit` |
| Using too narrow an integer type for edge counts/lengths | Overflows and breaks degree patterns | Choose numeric types fitting input limits |
| Running weak BFS along directed arcs only | Wrong weak-connectivity result | Build temporary undirected adjacency |
| Assuming passing degrees means Hierholzer cannot have bugs | ID/cursor bugs can still break routes | Cross-check with brute force on small graphs |

## 13. Independent Brute-Force Verification on Small Graphs

Because Euler conditions combine two easily misimplemented rules, a strong verification method uses an **independent oracle** on small edge counts:

> **Try all walks built by picking an unused next edge.** If some walk consumes all `m` edge IDs, an Euler trail exists.

### 13.1. Undirected Oracle

For `m\le10`:

1. Try each vertex `s` with at least one edge as the start.
2. Recurse `dfs(u, usedMask)`.
3. At `u`, try **every unused edge ID** incident to `u`.
4. For edge `\{u,v\}`, step to the other endpoint, mark ID, and recurse.
5. If used ID count equals `m`, an Euler trail exists.

This oracle uses no Euler theorems or degree formulas; it tests **the walk definition directly**, giving an independent structural check.

### 13.2. Directed Oracle

Same idea, except at `u` only try edge IDs with **source `from==u`**. If arc `v\to u` (`v\ne u`) enters `u`, it **cannot** be used to leave `u`.

To check circuits specifically, require the final vertex to equal the start vertex after exhausting all edges. For "any Euler trail," endpoints need not match.

### 13.3. Validating a Constructed Path

Whenever the solver returns `exists=true` and `m>0`, verify:

1. `path.length=m+1`.
2. Each consecutive pair in `path` matches **an unused physical edge**.
3. Mark that edge ID used; never match an already-used ID.
4. Undirected: accept either direction of the physical edge.
5. Directed: accept only exact direction `from\to to`.
6. At the end, **all `m` IDs** are consumed with none missed.
7. If `circuit=true`, start equals end; if `circuit=false` and `m>0`, start differs from end.

**With parallel edges**, when checking a vertex sequence, any unused ID with the right endpoints/direction may be matched. Parallel edges are interchangeable at the vertex-sequence level, yet **all IDs** must still be used.

### 13.4. Mandatory Test Cases

```text
Empty graph: n=0, m=0
Multiple vertices with no edges: n>0, m=0
Single undirected edge: 0--1
Single directed arc: 0->1
Undirected/directed triangles
Two disconnected triangles/cycles
One self-loop on a vertex
Two self-loops on the same vertex
Two parallel edges between the same two vertices
Four odd-degree vertices
Isolated vertex outside the edge-bearing component
Directed: balanced everywhere yet weakly disconnected
Directed: one +1/-1 pair yet weakly disconnected
Directed: one vertex with +2 imbalance
Directed: open Euler trail with no path back to start
```

When fuzzing, keep the seed, vertex count, order, and edge IDs. If precondition analysis disagrees with the oracle, print **degrees, components, and the edge array** to isolate minimal counterexamples.

## 14. Complexity

Let `n=|V|` and `m=|E|`, counting each physical edge once:

- Validating vertex index bounds: `O(m)`.
- Computing degrees and building adjacency lists: `O(n+m)`.
- Checking degree patterns: `O(n)`.
- Connectivity BFS/DFS on edge-bearing vertices: `O(n+m)`.
- Hierholzer with `cursor[]` and `used[]`: `O(n+m)`.
- Checking length/endpoints: `O(1)` beyond constructed data.

Total time:

\[
\boxed{O(n+m).}
\]

Auxiliary memory in the program:

- Degree arrays, `cursor[]`, `visited`: `O(n)`.
- Edge-ID adjacency lists: `O(n+m)`.
- Weak-connectivity neighbor lists: `O(n+m)`.
- Stack and Euler path: at most `O(m+1)` elements (when edges exist).

Hence total auxiliary memory is:

\[
\boxed{O(n+m).}
\]

If input is already in the needed adjacency form, some structures can be reused; however, directed cases still require clearly separating **weak** connectivity checks from **directed** edge traversal.

### Does Passing Preconditions Imply a Unique Euler Trail?

No. Existence conditions guarantee **at least one** valid walk. Hierholzer produces different routes when edge-ID order changes. Finding the **lexicographically smallest Euler trail** or **counting Euler trails** are distinct problems requiring extra constraints and algorithms.

## 15. Practice Exercises

**Exercise 1 — Open trail or circuit?** An undirected graph has edges `0--1,1--2`. Does an Euler trail exist? An Euler circuit?

*Answer:* an open trail from `0` to `2` exists; no circuit exists since `deg(0)=deg(2)=1`.

**Exercise 2 — Valid degrees, wrong connectivity.** Two disconnected triangles have every vertex of degree `2`. Is there an Euler circuit using all six edges?

*Answer:* no, because edge-bearing vertices belong to two distinct connected components.

**Exercise 3 — Isolated vertex.** Graph `n=4` has triangle `\{0,1,2\}` and isolated vertex `3`. Does an Euler circuit exist?

*Answer:* yes, `[0,1,2,0]`. Vertex `3` need not be visited since it has no incident edges.

**Exercise 4 — Self-loop.** A single-vertex undirected graph `0` has one self-loop `0--0`. What is `deg(0)` and the Euler route?

*Answer:* `deg(0)=2`. Euler circuit is `[0,0]`, traversing the single self-loop edge.

**Exercise 5 — Parallel edges.** Two vertices `0,1` are joined by two parallel physical edges. Compute degrees and state an Euler route.

*Answer:* both degrees are `2`, Euler circuit `[0,1,0]`, using each edge ID once.

**Exercise 6 — Directed conditions.** For `0\to1,1\to2`, compute `\Delta` and conclude.

*Answer:* `\Delta(0)=+1`, `\Delta(1)=0`, `\Delta(2)=-1`; edge-bearing vertices are weakly connected. Open Euler trail `[0,1,2]`, no circuit.

**Exercise 7 — Directed without strong connectivity.** Why is `0\to1\to2` still an Euler trail even though `2` cannot reach `0`?

*Answer:* an **open** trail does not need to return to its start. `+1/-1` balance plus weak connectivity on edge-bearing vertices suffices.

**Exercise 8 — Bad imbalance.** For `0\to1,0\to2`, why is there no Euler trail?

*Answer:* `\Delta(0)=+2`. A continuous walk cannot depart `0` twice without an edge returning to it.

**Exercise 9 — Why add a dummy edge?** When there are two odd vertices `s,t` (undirected), what does adding edge `s--t` prove?

*Answer:* both vertices become even, so the augmented graph has an Euler circuit. Deleting the dummy edge from that circuit yields an open Euler trail in the original graph.

**Exercise 10 — Directed dummy edge.** Given one `s` with `+1` and one `t` with `-1`, which way must the dummy arc point?

*Answer:* add `t\to s`, decreasing `\Delta(s)` by one and increasing `\Delta(t)` by one, balancing all vertices.

**Exercise 11 — Two different adjacencies.** A graph has arc `2\to5`. Why may weak-check adjacency add `2--5` bidirectionally while Euler-building adjacency must add only `2\to5`?

*Answer:* weak connectivity ignores directions to test if edge-bearing vertices share a component; building the route must follow **actual edge directions**.

**Exercise 12 — How many vertices in the route?** If an Euler trail uses `m=17` edges in a nonempty-edge graph, how long must the vertex list be?

*Answer:* `18` elements, as each edge step appends one vertex to the walk.

**Exercise 13 — Counting multiplicity.** With parallel edges, why can't you store `boolean hasEdge[u][v]` and compute degrees from it?

*Answer:* a boolean loses **edge multiplicity**; parallel edges collapse to one, corrupting degrees and required edge IDs.

**Exercise 14 — Designing tests.** Write a brute-force oracle for small graphs exploring unused edge-ID sequences. Why shouldn't the oracle reuse the same degree formulas to decide existence?

*Answer:* the oracle's purpose is **independent verification** of the theorem and precondition code; reusing the same formulas risks hiding shared bugs in both.

## 16. Checklist Before Concluding an Euler Trail Exists

Before running Hierholzer, verify:

1. **Does the problem require using every edge once or every vertex once?** Euler vs. Hamilton?
2. **Directed or undirected?** Check `deg` vs. `in/out` accordingly.
3. **Self-loops or parallel edges?** Undirected self-loops add `2` to degree; every edge gets a unique ID.
4. **Isolated vertices?** When edges exist, check connectivity only over edge-incident vertices.
5. **If undirected:** is the odd-degree vertex count `0` or `2`?
6. **If directed:** are all `\Delta` equal to `0`, or exactly one `+1` and one `-1`?
7. **Is the right connectivity satisfied?** Undirected connected on edge-bearing vertices, or directed **weakly** connected on edge-bearing vertices.
8. **Is the start vertex valid?** Odd vertex when 2 odd; `+1` vertex when directed open; any edge-bearing vertex for a circuit.
9. **Is `m=0` handled properly?** Never access nonexistent vertices.
10. **Does Hierholzer consume each ID once in the right direction?** Check `usedEdges==m`, `path.size()==m+1`, and start/end vertices.

## Key Takeaways

For **undirected** graphs with edges, necessary and sufficient conditions for an Euler trail are:

\[
\boxed{\text{Connected on edge-bearing vertices}\ \land\
\text{odd-degree vertex count is }0\text{ or }2.}
\]

**0 odd vertices** yields an Euler circuit; **2 odd vertices** yields an open Euler trail.

For **directed** graphs, **weak** connectivity on edge-bearing vertices is required together with:

- Either `inDegree(u)=outDegree(u)` at every vertex ⇒ Euler circuit.
- Or exactly one vertex with `out-in=+1`, one vertex with `out-in=-1`, and all others balanced ⇒ open Euler trail from `+1` to `-1`.

Once preconditions pass, run **Hierholzer with edge IDs, adjacency cursors, and a stack** in **`O(V+E)`** time. Never confuse **weak connectivity** with strong connectivity in open directed trails, never miscount self-loops, never merge parallel edges, and never force isolated vertices onto the route. **Degree and connectivity preconditions must both be established before building the path.**
