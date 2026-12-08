# Bidirectional Search and Meeting Conditions

**Bidirectional search** is a technique that searches simultaneously forward from the **start state** s toward the goal and backward from the **goal state** t along reversed transitions. The two halves can be **joined** (*meet/join*) when they represent a valid meeting point. The most common purpose is finding a shortest path in an unweighted state graph while exploring fewer states than unidirectional BFS.

The key point is not merely "running two BFSs": one must clearly specify the **two-sided meeting condition**. For finding a shortest path in a complete state graph, the simplest condition is **both sides reaching the exact same state v**, i.e., `visitedFromStart[v] && visitedFromGoal[v]`. For problems with resources, half-path constraints, or **meet-in-the-middle** setups, the two half-states must also be **compatible** under additional constraints; joining carelessly on a matching position alone can yield an invalid path.

This lesson presents the foundations, an optimality proof for **layer-by-layer** bidirectional BFS, handling **directed graphs**, path reconstruction, when **not** to stop on first contact, complexity, connection to meet-in-the-middle, and a standalone **Java 17+ program** verified against unidirectional BFS.

## 1. State graphs and the idea of meeting in the middle

Consider a problem with state set S, start state s, target set or single goal t, and valid transition relation:

\[
x\longrightarrow y\quad\Longleftrightarrow\quad
\text{a valid transformation turns x into y}.
\]

Treat each state as a **vertex** and each transformation as a **directed edge**. If every transition costs 1, **BFS** finds a fewest-step path.

Unidirectional BFS from s explores distance layers sequentially:

~~~text
L0(s): state s
L1(s): states at distance exactly 1 from s
L2(s): states at distance exactly 2 from s
...
Ld(s): states at distance exactly d from s
~~~

If t is at distance d from s and the average branching factor is b, an idealized search tree may explore roughly:

\[
1+b+b^2+\cdots+b^d=O(b^d)
\]

states when few duplicates collide.

**Bidirectional search** simultaneously explores from t **backward** toward s. A path of length d can split into a first half of roughly \(d/2\) and a second half of roughly \(d/2\); each side only needs to explore to depth around \(d/2\). In a uniform-branching model, intuitive cost can drop from \(O(b^d)\) to \(O(b^{d/2})\) per side.

That is a **conditional estimate**, not a guarantee for all graphs. If backward branching is huge, the goal is not explicitly known, inverse transitions cannot be constructed, or the two sides are unbalanced, bidirectional search may offer no advantage.

### A quick diagram

~~~text
Forward BFS from s              Backward BFS from t

       s                              t
      / \                            / \
     ... ...                       ... ...
        \                           /
         \           v             /
          \-------- meet ---------/

   s -> ... -> v         v -> ... -> t

Join the two halves into s -> ... -> v -> ... -> t
~~~

**The t-side segment**, built backward, must be oriented forward when reconstructing. Never join into s→...→v→...→t unless the t-side sequence actually consists of valid forward steps from v to t.

## 2. Basic meeting condition: the same state

Given directed graph G, define:

- \(dist_F[v]\): shortest step count from s to v.
- \(dist_B[v]\): shortest step count from v to t, computed by BFS from t on the **reversed-edge graph** \(G^R\).
- \(parent_F[v]\): predecessor of v on an s→v path.
- \(parent_B[v]\): **next forward step** from v toward t, recorded when discovering v via BFS on \(G^R\).

If a vertex v has been discovered from both sides, the two halves join:

\[
\boxed{length(s\leadsto v\leadsto t)=dist_F[v]+dist_B[v].}
\]

Meeting condition:

\[
\boxed{dist_F[v]\ge0\ \text{and}\ dist_B[v]\ge0.}
\]

In unweighted BFS, each assigned \(dist_F,dist_B\) is already the **shortest distance** to v in its respective direction. Hence joining through v yields a **valid path** from s to t, and if v is an optimal meeting point, total length equals \(dist(s,t)\).

However, **"v has appeared on both sides" is not by itself sufficient to guarantee that v's length is minimal among all meeting points**. An expansion and termination rule is required to ensure no shorter-total meeting point was missed.

### States must be defined completely

If a problem has state `(v, keyMask, fuel, phase)`, comparing only `v` between both sides is **insufficient**. Two halves reaching the same location with different key permissions, remaining resources, times, or transition phases may be **incompatible**.

With full-state BFS, **exact match on the entire meaningful state** is the natural meeting condition, provided backward search truly represents paths from that state to the goal. With **heterogeneous two-half representations**, a **custom join relation** is needed (see Section 11).

## 3. Directed graphs: the goal side must use reversed edges

If a valid edge \(u\to v\) exists, the forward side can step u→v; the backward side starting from t must traverse **v→u in the reversed graph**. Then when backward BFS discovers u from v, it knows a **valid forward step** is u→v.

Define:

\[
G^R=(V,\{(v,u)\mid (u,v)\in E\}).
\]

BFS from t on \(G^R\) computes accurately:

\[
dist_{G^R}(t,v)=dist_G(v,t).
\]

This is why **incoming neighbor lists** (*reverse adjacency*) are needed when a graph is directed.

### Counterexample for reversing direction wrongly

Suppose the graph has only:

~~~text
8 -> 0
~~~

Query s=0, t=8 has **no path**. If starting from t=8 and reusing the **forward** edge 8→0, treating 0 as a meeting point, we would falsely report a path 0→8.

Backward BFS must ask **who has an edge entering 8**; in this graph no vertex does. Conversely, query s=8, t=0 has a direct path of length 1.

For **undirected graphs**, every edge u–v works in both directions, so forward and backward adjacencies match. Even so, general code for **directed graphs** should build both `out[u]` and `in[v]`.

### Generating predecessors in state-transformation problems

If forward transitions are `x -> 2*x` or `x -> x+1` within a finite state domain, the backward side from y must generate **valid predecessors**:

- From `x -> x+1`: predecessor `y-1` (if within domain).
- From `x -> 2*x`: predecessor `y/2` **only when y is even**, and within domain.

Not every transformation has a **unique inverse function**. Some operations are irreversible, have multiple predecessors, or have restricted domains. The requirement for backward search is generating **all states that can step forward in one move into y**, not necessarily having a one-to-one inverse function.

## 4. Correct stopping rule for bidirectional BFS

Multiple implementations exist. This lesson picks a readily provable variant:

1. Forward BFS from s and backward BFS from t, each with its **own queue and distance table**.
2. **Expand one entire layer** on the forward side.
3. If meeting points exist, examine all meeting points discovered in that layer, pick the smallest `dist_F+dist_B` sum (tie-breaking by smallest meeting vertex ID), and stop.
4. If none met, **expand one entire layer** on the backward side and check identically.
5. Continue alternating **one forward layer, one backward layer** until meeting or one side runs out of expandable layers.

Crucially, **each turn expands one full layer**, never popping an arbitrary single vertex from one side and stopping on the first intersection.

### Why expand an entire layer?

BFS guarantees all vertices in the same layer share the **same distance** from that side. Multiple meeting points can arise within one layer; picking the **minimum distance sum** among them avoids unprincipled dependence on adjacency order.

With this **uniform alternating layer schedule**, after k−1 full turns, both forward and backward sides know all vertices up to depth k−1. If no intersection has occurred yet:

- No s→t path of length **≤2k−2** can exist, because any such path must contain a vertex at distance **≤k−1** from s and **≤k−1** from t.
- After expanding forward to depth k, any path of length **2k−1** must have a point at distance ≤k from s and ≤k−1 to t, so if a length-(2k−1) path exists, both sides will meet.
- If the forward side has not met yet, expanding backward to depth k ensures any path of length **2k** has a point at distance ≤k from both ends, so they will meet.

Therefore, the **first meeting after a full layer** under this uniform schedule finds the **shortest** distance. The argument holds for directed graphs because the backward side uses \(G^R\).

### When both sides meet across an edge instead of at a vertex

One can implement a variant detecting an **edge crossing between the two visited regions** \((u,v)\) with u visited forward and v visited backward, giving candidate:

\[
dist_F[u]+1+dist_B[v].
\]

This condition is also valid if **edge u→v truly exists**, though stopping and reconstruction rules must be proven accordingly. The Java code chooses **meeting at the same vertex discovered by both sides**, keeping the explanation concise.

### Optimization by picking the smaller frontier

A practical variant expands whichever side has the **smaller frontier** to balance state counts. However, when the two sides grow at **unequal depths**, returning the **first intersection candidate** without maintaining a **proper lower bound** for unexplored paths no longer guarantees shortest length by the argument above.

To use an arbitrary expansion schedule, you need to add:
- A variable `best` tracking the shortest joining candidate discovered so far.
- A **proven** stopping condition based on unprocessed layer distances and settled states of both sides.
- Vertex/edge meeting checks consistent with that bound condition.

**Do not switch from alternating layers to "always expand smaller frontier" while keeping the old stopping proof.** The Java code intentionally uses uniform alternation to illustrate correctness.

## 5. Directed example: multiple meeting points and misleading edges

Consider vertices 0..10 and the following directed edges, **in insertion order**:

~~~text
0->1, 0->2
1->3, 1->4
2->4, 2->5
3->6
4->6, 4->7
5->7
6->8, 7->8
8->0
9->10
~~~

This is a **directed graph** with cycle 8→0 and a separate component 9→10.

Query from s=0 to t=8:

~~~text
                 0
               /   \
              1     2
             / \   / \
            3   4     5
             \ / \   /
              6   7
               \ /
                8
                |
                v
                0    (back edge to 0)
~~~

There are multiple paths of length 4:

~~~text
0 -> 1 -> 3 -> 6 -> 8
0 -> 1 -> 4 -> 7 -> 8
0 -> 2 -> 4 -> 7 -> 8
0 -> 2 -> 5 -> 7 -> 8
~~~

The algorithm finds one shortest path, **without needing to list all tied paths**.

### How do the two sides grow?

Forward BFS from 0:

~~~text
F0 = {0}
F1 = {1,2}
F2 = {3,4,5}
~~~

Backward BFS from 8 along **reversed edges**:

~~~text
B0 = {8}
B1 = {6,7}
B2 = {3,4,5}
~~~

Alternating schedule:

| Turn | Expanding side | Newly reached states | Met? |
|---|---|---|---|
| 1 | F: depth 0→1 | 1,2 | No |
| 2 | B: depth 0→1 | 6,7 | No |
| 3 | F: depth 1→2 | 3,4,5 | No |
| 4 | B: depth 1→2 | 3,4,5 | **Yes** |

All meeting points 3, 4, 5 have:

\[
dist_F[v]=2,\quad dist_B[v]=2,\quad
dist_F[v]+dist_B[v]=4.
\]

Under tie-break rule **smallest meeting vertex ID**, **v=3** is chosen. Then:

~~~text
Forward segment  0 -> 1 -> 3
Target segment   3 -> 6 -> 8
Returned path    0 -> 1 -> 3 -> 6 -> 8
Length: 4
~~~

### Reversing query direction

- `8→0` has a direct edge of length **1**.
- `0→8` has length **4**.
- `0→10` has **no path**, because 9→10 lies in a component unreachable from 0.
- `9→10` has length **1**, yet `10→9` has no path.

This demonstrates **you cannot swap the two roles while ignoring edge directions**.

## 6. Reconstructing the path from two parent tables

To return not only length but also the **state sequence**, store two tables:

- `parentF[v]`: predecessor on a shortest path **s→v**.
- `parentB[v]`: next state on a shortest path **v→t** in the original graph.

When backward BFS at vertex u discovers predecessor v because the original graph has edge v→u, record:

~~~text
parentB[v] = u
~~~

That is a **forward step from v to u**, not a backward step. Following `parentB` from the meeting point toward the goal is completely valid.

Given meeting point `meet`:

1. Walk backward from `meet` along `parentF` to s, collect vertices, and **reverse** the list.
2. Walk forward from `parentB[meet]` along `parentB` to t, **appending** to the list.
3. Start the second half from `parentB[meet]`, not from `meet` again, to avoid **repeating the meeting vertex twice**.

Pseudocode:

~~~text
prefix = [meet, parentF[meet], parentF[parentF[meet]], ... ,s]
reverse(prefix)

suffix = []
v = parentB[meet]
while v != -1:
    suffix.add(v)
    v = parentB[v]

path = prefix + suffix
~~~

When s=t, the shortest path is `[s]`, length 0, with no two-sided expansion needed.

### Verifying reconstruction

For path `[v0,v1,...,vd]`, we must have:

- `v0==s`, `vd==t`.
- Every consecutive pair `vi→v(i+1)` is a **valid forward edge in the original graph**.
- Edge count `path.size()-1` equals `dist_F[meet]+dist_B[meet]`.
- On unweighted graphs, if the algorithm found the shortest distance, the reconstructed path must achieve that exact distance.

Not every application needs the path; if only asking "reachable?" or "fewest steps?", parent tables can be omitted to save memory.

## 7. Java 17+: directed bidirectional BFS, meeting condition, and path

**BidirectionalStateSearchDemo.java** compiles and runs directly with JDK 17 or newer. It uses a directed graph maintaining **two adjacency lists**: outgoing edges from u and incoming edges for finding predecessors.

API contract:

- `DirectedGraph(int n,int[][] edges)` accepts n≥0 with directed endpoints in `0..n-1`. Allows self-loops, parallel edges, and disconnected graphs.
- `shortestPath(s,t)` returns shortest length in **edge count**, vertex path list, meeting vertex, and number of vertices **expanded from the queue** by each side.
- `distance==-1` with `path=[]` means **unreachable**; `s==t` always returns distance 0 and a single-vertex path.
- If multiple shortest paths exist, returns one according to adjacency order and the **tie-break rule of smallest meeting vertex ID within the same layer**.
- The code expands **one complete s-layer**, then **one complete t-layer**, matching the stopping proof in Section 4.
- `expandedFromStart/expandedFromGoal` count vertices popped from queues for expansion, not discovered vertices; they are diagnostic counters, not path lengths.

**Complete Java 17 code:**

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BidirectionalStateSearchDemo {
    record Result(
        int distance,
        List<Integer> path,
        int meetingVertex,
        int expandedFromStart,
        int expandedFromGoal
    ) {
        boolean reachable() {
            return distance >= 0;
        }
    }

    static final class DirectedGraph {
        final int n;
        final List<List<Integer>> out;
        final List<List<Integer>> incoming;

        DirectedGraph(int n, int[][] edges) {
            if (n < 0) {
                throw new IllegalArgumentException("negative vertex count");
            }
            Objects.requireNonNull(edges, "edges");
            this.n = n;
            out = new ArrayList<>();
            incoming = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                out.add(new ArrayList<>());
                incoming.add(new ArrayList<>());
            }

            for (int[] e : edges) {
                if (e == null || e.length != 2
                        || e[0] < 0 || e[0] >= n
                        || e[1] < 0 || e[1] >= n) {
                    throw new IllegalArgumentException("invalid directed edge");
                }
                out.get(e[0]).add(e[1]);
                incoming.get(e[1]).add(e[0]);
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= n) {
                throw new IllegalArgumentException("invalid vertex");
            }
        }

        // Expand EXACTLY one full BFS layer.
        // Return the best newly discovered meeting vertex in this layer,
        // or -1 if the two visited sets have not met.
        private int expandOneLayer(
            ArrayDeque<Integer> queue,
            List<List<Integer>> adjacency,
            int[] hereDist,
            int[] otherDist,
            int[] hereParent
        ) {
            int layerSize = queue.size();
            int bestMeet = -1;
            int bestLength = Integer.MAX_VALUE;

            for (int i = 0; i < layerSize; i++) {
                int u = queue.remove();

                for (int v : adjacency.get(u)) {
                    if (hereDist[v] != -1) {
                        continue;
                    }

                    hereDist[v] = hereDist[u] + 1;
                    hereParent[v] = u;
                    queue.add(v);

                    if (otherDist[v] != -1) {
                        int length = hereDist[v] + otherDist[v];
                        if (length < bestLength
                                || (length == bestLength
                                    && (bestMeet == -1 || v < bestMeet))) {
                            bestLength = length;
                            bestMeet = v;
                        }
                    }
                }
            }
            return bestMeet;
        }

        private Result reconstruct(
            int meet, int[] forwardParent, int[] backwardParent,
            int[] forwardDist, int[] backwardDist,
            int expandedF, int expandedB
        ) {
            List<Integer> path = new ArrayList<>();

            // This half is read backward; reverse it before joining.
            for (int v = meet; v != -1; v = forwardParent[v]) {
                path.add(v);
            }
            Collections.reverse(path);

            // parentB[v] points to the NEXT original forward state v->t.
            for (int v = backwardParent[meet]; v != -1;
                    v = backwardParent[v]) {
                path.add(v);
            }

            int length = forwardDist[meet] + backwardDist[meet];
            if (path.size() != length + 1) {
                throw new IllegalStateException("invalid reconstructed path");
            }
            return new Result(
                length, List.copyOf(path), meet, expandedF, expandedB
            );
        }

        Result shortestPath(int source, int target) {
            checkVertex(source);
            checkVertex(target);

            if (source == target) {
                return new Result(
                    0, List.of(source), source, 0, 0
                );
            }

            int[] forwardDist = new int[n];
            int[] backwardDist = new int[n];
            int[] forwardParent = new int[n];
            int[] backwardParent = new int[n];
            Arrays.fill(forwardDist, -1);
            Arrays.fill(backwardDist, -1);
            Arrays.fill(forwardParent, -1);
            Arrays.fill(backwardParent, -1);

            ArrayDeque<Integer> forwardQueue = new ArrayDeque<>();
            ArrayDeque<Integer> backwardQueue = new ArrayDeque<>();
            forwardQueue.add(source);
            backwardQueue.add(target);
            forwardDist[source] = 0;
            backwardDist[target] = 0;
            int expandedF = 0;
            int expandedB = 0;

            while (!forwardQueue.isEmpty() && !backwardQueue.isEmpty()) {
                int forwardLayerSize = forwardQueue.size();
                int meet = expandOneLayer(
                    forwardQueue, out,
                    forwardDist, backwardDist, forwardParent
                );
                expandedF += forwardLayerSize;
                if (meet != -1) {
                    return reconstruct(
                        meet, forwardParent, backwardParent,
                        forwardDist, backwardDist, expandedF, expandedB
                    );
                }

                int backwardLayerSize = backwardQueue.size();
                meet = expandOneLayer(
                    backwardQueue, incoming,
                    backwardDist, forwardDist, backwardParent
                );
                expandedB += backwardLayerSize;
                if (meet != -1) {
                    return reconstruct(
                        meet, forwardParent, backwardParent,
                        forwardDist, backwardDist, expandedF, expandedB
                    );
                }
            }

            return new Result(
                -1, List.of(), -1, expandedF, expandedB
            );
        }
    }

    static void printRoute(
        DirectedGraph graph, int source, int target
    ) {
        Result r = graph.shortestPath(source, target);
        System.out.println(
            source + "->" + target
            + ": distance=" + r.distance()
            + ", path=" + r.path()
            + ", meet=" + r.meetingVertex()
            + ", expanded=" + r.expandedFromStart()
            + "/" + r.expandedFromGoal()
        );
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0, 1}, {0, 2},
            {1, 3}, {1, 4},
            {2, 4}, {2, 5},
            {3, 6},
            {4, 6}, {4, 7},
            {5, 7},
            {6, 8}, {7, 8},
            {8, 0},
            {9, 10}
        };

        DirectedGraph graph = new DirectedGraph(11, edges);
        printRoute(graph, 0, 8);
        printRoute(graph, 0, 7);
        printRoute(graph, 8, 0);
        printRoute(graph, 4, 8);
        printRoute(graph, 0, 10);
        printRoute(graph, 9, 10);
        printRoute(graph, 0, 0);

        DirectedGraph empty = new DirectedGraph(0, new int[][] {});
        System.out.println("Empty graph constructed: " + empty.n);

        try {
            graph.shortestPath(0, 11);
        } catch (IllegalArgumentException e) {
            System.out.println("Invalid vertex rejected: "
                + e.getMessage());
        }

        try {
            new DirectedGraph(3, new int[][] {{0, 3}});
        } catch (IllegalArgumentException e) {
            System.out.println("Invalid edge rejected: "
                + e.getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac BidirectionalStateSearchDemo.java
java BidirectionalStateSearchDemo
~~~

**Exact stdout for the data above:**

~~~text
0->8: distance=4, path=[0, 1, 3, 6, 8], meet=3, expanded=3/3
0->7: distance=3, path=[0, 1, 4, 7], meet=4, expanded=3/1
8->0: distance=1, path=[8, 0], meet=0, expanded=1/0
4->8: distance=2, path=[4, 6, 8], meet=6, expanded=1/1
0->10: distance=-1, path=[], meet=-1, expanded=3/2
9->10: distance=1, path=[9, 10], meet=10, expanded=1/0
0->0: distance=0, path=[0], meet=0, expanded=0/0
Empty graph constructed: 0
Invalid vertex rejected: invalid vertex
Invalid edge rejected: invalid directed edge
~~~

### Reading each part of the code

**Adjacency lists:** `out[u]` stores vertices v with forward edge u→v; `incoming[v]` stores predecessors u with u→v. The backward side must not use `out` on directed graphs.

**Distance tables:** `forwardDist` and `backwardDist` start at -1 (unvisited). Source s and target t have distance 0 on their respective sides.

**Expanding one exact layer:** `layerSize=queue.size()` is captured **before** the loop. Each element currently in the queue belongs to the current layer; newly discovered states are pushed to the back and **not expanded immediately** in that turn.

**Meeting point:** as soon as v is newly discovered from one side, if `otherDist[v]!=-1`, we have a path candidate. The function inspects **all candidates in the layer**, picking the smallest total distance and tie-breaking by ID.

**Saving parents:** when the backward side discovers v from u via `incoming[u]`, it records `backwardParent[v]=u`; that is the forward step v→u in the original graph. This lets us stitch the path without reversing edges.

**Stopping schedule:** loop one forward layer then one backward layer, stopping when an intersection is found after a full layer. If either queue empties without meeting, no path exists from s to t.

**Do not judge cost by expanded alone:** the two counters count vertices popped from queues; real work also depends on scanned edges. A vertex with huge out-degree can cost a lot of work while incrementing `expanded` by only one.

## 8. Correctness: meeting condition and shortest length

Proof in three steps.

### Step A — Distances on each side are exact

BFS traverses edges of weight 1 in layers. When a vertex v is first discovered from s, `forwardDist[v]` is the fewest edges from s to v. When v is discovered from t via `incoming`, `backwardDist[v]` is the fewest edges from v to t **in the original graph**.

### Step B — Joining produces a valid path

When v has been discovered by both sides, the first half s→v via `forwardParent` and the second half v→t via `backwardParent` both consist of valid forward edges. Total length is `forwardDist[v]+backwardDist[v]`. The two halves do not need the same parent tie-breaker, only that each half is valid and achieves its stored distance.

### Step C — Stopping at the first meeting after a layer is optimal

Suppose k−1 layers of each side have been expanded without meeting. If a path of length at most \(2k-2\) existed, along it there would exist a vertex z at distance ≤k−1 from s and ≤k−1 from t; BFS would have already discovered z on both sides, contradiction.

After expanding layer k on the s-side, if a path of length \(2k-1\) exists, take the vertex at position k from s on that path: distance ≤k from s, ≤k−1 to t. Both sides must meet. Since no path shorter than \(2k-1\) exists, meeting on this turn gives minimum distance \(2k-1\).

If still no meeting, expand layer k on the t-side. If a path of length \(2k\) exists, the vertex at position k on the path is at distance ≤k from both s and t. Both sides meet, and since no path of length ≤\(2k-1\) exists, the shortest length is \(2k\).

The s=t case is handled separately at distance 0. Because the code's expansion schedule is strictly **F layer k then B layer k**, checking for meetings after each layer, any returned path is guaranteed shortest.

### When the two halves share states outside the meeting point

In basic shortest-path search, if two joined subpaths form a **walk with repeated states**, that walk cannot be a shortest path when cycles have positive length (each edge costs 1). Since the algorithm stops at optimal length, the constructed path is a shortest path. If a problem enforces **simple paths with consumable resources depending on visited vertices**, that is a **different state-space problem**: history/resource constraints must be preserved in the state, not just vertex v.

## 9. When is bidirectional search faster?

In a **uniform branching tree** with b child states per level and shortest distance d, one-sided BFS can touch roughly \(b^d\) states. Bidirectional search balancing both depths around d/2 explores roughly:

\[
O(b^{d/2})+O(b^{d/2})=O(b^{d/2}).
\]

For example, if b=4 and d=10:

- Unidirectional tree model: depth 10 can have \(4^{10}=1,048,576\) states.
- Balanced bidirectional: each side goes to depth ~5, with deepest level per side roughly \(4^5=1,024\) states.

This is a **theoretical branching-tree illustration**, not the exact vertex count visited in every graph. Duplicate states, edge directions, distribution of goal paths, memory, and intersection detection strongly alter practical performance.

### Worst-case complexity

On a finite graph with V vertices and E edges, building reverse adjacency takes **O(V+E)** time and space. In a single query, each BFS discovers each vertex at most once and scans relevant edges at most once per side:

\[
\boxed{\text{Worst-case time }O(V+E).}
\]

Distance tables, parent tables, and two queues take O(V). Forward/backward adjacency takes O(V+E). The reconstructed path has at most O(V) vertices.

Bidirectional BFS **does not improve the worst-case asymptotic bound** over unidirectional BFS. Its main benefit is **shrinking the practical search region** when both sides grow nicely and meet early.

### Cases where it does not help

- Goal is not explicitly specified, e.g., "reach any state satisfying property P" with no finite, sound backward initialization.
- Predecessors cannot be listed or computing predecessors is very expensive.
- One side has a massive backward branching factor; unbalanced despite halving distance.
- s is close to t (0–1 edges): a regular BFS is already cheap.
- Many queries share the same source s: running **one BFS from s** and reusing results can outperform rerunning bidirectional search for every target.
- Graph has non-uniform weights: bidirectional BFS no longer minimizes total cost if expanding by edge count.

## 10. Meeting at a vertex vs. meeting across an edge

Two common variants exist.

**Meeting at vertex v:** when both sides have reached v, candidate length is:

\[
dist_F[v]+dist_B[v].
\]

Path: s→...→v→...→t. This is what the code uses.

**Meeting across edge \((u,v)\):** when u is on the forward side and v is on the backward side, and **forward edge u→v exists**, candidate length is:

\[
dist_F[u]+1+dist_B[v].
\]

Path: s→...→u→v→...→t. This is valid provided **u→v actually exists and the halves do not violate other constraints**.

Do not accidentally add 1 when meeting at the **same vertex**, or forget to add 1 when meeting across **an edge**. If the halves have lengths a, b:

~~~text
Meet at vertex v:   total = a + b
Meet across edge u->v: total = a + 1 + b
~~~

In general state-space search, an edge-meeting condition can also be a **valid transition** between two state summaries, not necessarily a prebuilt edge in an explicit graph.

## 11. Meeting conditions when two sides carry resources or differing info

This is easily overlooked if you only know "two visited sets intersect."

### 11.1. Same position but incomplete state

Suppose the true state is:

~~~text
(position, collectedKeys, remainingFuel)
~~~

A half-path reaching position v with `collectedKeys=01` might not join with another half needing `collectedKeys=11`; remaining fuel might also fall short for the second leg.

When defining a full state graph, the two sides must match on **complete states**, or by a sound relation derived from continuation logic. Comparing `position` alone creates **false positives**.

### 11.2. Total budget

If a problem allows at most B units of a resource and each half has additive cost/resource usage, a candidate meeting condition may be:

\[
samePosition\ \land\ cost_F+cost_B\le B.
\]

If required to use **exactly B**, replace \(\le B\) with \(=B\). Be sure resources are not **double-counted at the meeting point**, and non-additive constraints are checked separately.

Example: left half uses 3 energy, right half uses 4, budget B=6. Even if both halves meet at the same position, **they cannot join**, since 3+4=7>B.

### 11.3. Non-overlapping object constraints

In **simple-path** problems or single-use items, if each half tracks the set of used objects:

\[
Used_F\cap Used_B=\varnothing
\]

may be required, once how the **shared meeting point is counted** is clarified. If both halves include meeting vertex v in their visited sets, the intersection may contain v but no other vertices when simple paths are required and each half represents a simple path.

Without checking this condition, two individually valid halves can combine into an itinerary repeating forbidden objects.

### 11.4. Boundary condition between two halves

In some problems, the two halves stop at distinct states p, q; they can join if:

\[
Compatible(p,q)=true.
\]

For instance, a transition **p→q** must exist, joining time/distance must satisfy bounds, or two assignment halves must not conflict. In that case, `p==q` is **not required**, yet a **valid joining certificate** is mandatory.

**General rule:** the left-half representation, right-half representation, and join condition must suffice to guarantee that after joining we obtain a **complete valid solution**. Search speed never compensates for a broken join predicate.

## 12. Connection to meet-in-the-middle

**Bidirectional BFS** and **meet-in-the-middle (MITM)** share the same intuition: split the problem into two halves, process each separately, and **join compatible results**. Yet they are not the exact same algorithm.

### Bidirectional BFS

- Both sides walk from s and t inside the state graph.
- Tracks **distances from both ends**.
- Meeting point is typically the **same state**.
- Objective can be fewest-step paths.
- Stops by layer/bound rules to guarantee optimality.

### Meet-in-the-middle for combinatorics

For **subset sum** with n numbers: split the array into two halves, enumerate subset sums of each half (about \(2^{n/2}\) per side), and find pairs summing to target:

\[
sumLeft+sumRight=T.
\]

Here there is **no graph vertex** both BFSs walk into. The join condition is a **sum equation**, not state equality. If constraints on element counts, groups, order, or choice conflicts also apply, include all of them in the join condition.

Thus:

- In shortest path: **join is state intersection** or a valid connecting edge.
- In combinatorial MITM: **join is a compatibility relation** between two half-solution summaries.
- Both must prove **every valid solution has a split that is considered**, and **every joined pair yields a valid solution**.

### Choosing data structures for joining

- **HashSet/HashMap**: exact state/complement lookup by key, O(1) average per lookup.
- **Sort + two pointers**: sum matching or order comparisons, O(K log K) preprocessing and potentially O(K) scan.
- **Array dist/parent tables**: great when states are integer IDs in `0..V-1`, as in the Java demo.
- **Bitmask-compressed states**: when the item set is small, test conflicts via `maskL & maskR` or combine masks.
- **Indexing by common key**: group by position, timestamp, or boundary signature to avoid checking all \(O(|L||R|)\) pairs.

A good join must be **correct before it is fast**.

## 13. Weighted problems: do not use plain BFS

If steps have differing non-negative weights, fewest edges does not necessarily mean lowest total cost.

Example:

~~~text
s -> a  (100)
s -> b  (1)
b -> a  (1)
~~~

The fewest-edge path s→a has **1 edge yet cost 100**. Path s→b→a has **2 edges yet cost 2**. BFS (one-sided or bidirectional) minimizing edge count will **not solve** total-weight minimization.

Options:

- All weights equal 1: **bidirectional BFS** as in this lesson.
- Weights only 0 or 1: **0–1 BFS** is suitable; making it bidirectional requires designing a proper stopping rule.
- Non-negative weights: **Dijkstra**, or **bidirectional Dijkstra** with priority queues on both sides.
- Negative edges exist: Dijkstra is wrong in general; choose a solution fitting the graph and negative-cycle conditions.

### Stopping condition for bidirectional Dijkstra

A bidirectional Dijkstra variant maintains:

- Tentative distances from s and t (backward side uses reversed edges).
- Two sets of **settled** vertices per Dijkstra, not merely discovered ones.
- Variable \(\mu\) holding the length of the **best complete s→t path candidate** discovered via valid joining vertices/edges.

When the minimum unprocessed priorities in the two queues are \(minKey_F,minKey_B\), a classic stopping condition valid **with a complete \(\mu\)-update invariant and non-negative weights** is:

\[
\boxed{minKey_F+minKey_B\ge \mu.}
\]

Never copy BFS's "first intersection" rule into bidirectional Dijkstra. In Dijkstra, the **first overlap** of newly discovered sets does not guarantee the shortest path. You must prove bounds and update candidates as the two search regions meet.

## 14. Common mistakes

| Mistake | Consequence / Fix |
|---|---|
| t-side uses forward edges in a directed graph | Wrongly finds t→s instead of s→t; use reverse adjacency |
| Initializing only one visited table | Both sides overwrite each other's tracking |
| Not storing separate dists | Cannot compute total distance at meeting point |
| Stopping on a state matching position but differing resources | Invalid joined solution |
| Joining across an edge without checking the edge exists | Emits a nonexistent transition |
| Adding 1 when meeting at a vertex | Off by one |
| Forgetting to add 1 when meeting across an edge | Off by one |
| Reversing the t-side half wrongly | Prints backward edges |
| Repeating the meeting vertex twice | Extra vertex in list, distance mismatch |
| Not handling s=t | May search cycles or report unreachable |
| Stopping at an arbitrary intersection on an unbalanced schedule | Risks missing shorter candidates |
| Not expanding the entire current layer | Fails to check equal-level BFS candidates properly |
| Confusing expanded count with dist | Popped vertex count differs from path edge count |
| Assuming bidirectional BFS is always faster than unidirectional | Can pay extra predecessor generation and memory |
| Applying BFS to unequal weights | Optimizes steps, not total cost |
| Not validating state IDs | Out-of-bounds array access |
| Using reverse adjacency on undirected graphs but adding only one direction | Drops valid neighbors |
| Treating overlapping visited sets as sufficient for simple-path mask constraints | Can repeat used objects |
| Forgetting two-half budget condition | Joined path exceeds resource budget |
| Reusing old queues across queries | Prior query state leaks into next query |
| Not validating the path against original edges | Can print an invalid undirected-looking path |
| Forgetting unreachable case | Must return empty path and distance=-1 per contract |

### Performance and arithmetic hazards

In a finite integer-ID graph, `dist` never exceeds vertex count minus one for a shortest simple path. Using `int` for step count is usually sensible within Java array bounds. If states are generated implicitly with step/state counts exceeding integer limits, choose wider counters and suitable storage.

For huge graphs where states are strings, tuples, or objects, hashing/equality must be **accurate and stable**. If two logically equal states have different hashes due to faulty canonicalization, two-sided intersection can fail even when a path exists.

## 15. Correctness testing and independent oracles

For fewest-step paths, a **standard unidirectional BFS** is a simple oracle independent of two-sided splitting logic. For each query (s,t):

1. Run plain BFS from s on **forward edges**, obtaining `distanceReference[t]`.
2. Run bidirectional BFS, obtaining `distanceBidirectional`.
3. Require both distances to be **equal**, including when both are -1.
4. If a path exists, check the returned list starts at s, ends at t, and every consecutive pair is a **real forward edge**.
5. Check `path.size()-1==distanceBidirectional`.
6. Test many random **directed** graphs, including cycles, self-loops, parallel edges, isolated vertices, and one-way components.
7. Test s=t, unreachable targets, and cases where t has edges to s while s cannot reach t.
8. Reverse edge ordering: distance must stay identical, even if the **specific path or meeting vertex** changes.

### Test catching edge-reversal bugs

~~~text
Graph: 8 -> 0
Query: 0 -> 8
Expected: unreachable
~~~

If "BFS from t" walks forward edge 8→0, the program sees 0 from the goal side and falsely concludes path 0→8 exists. This tiny test catches severe orientation bugs.

### Testing meetings at even and odd path lengths

- A path of length **3** can meet once forward has expanded depth **2** and backward has expanded depth **1**.
- A path of length **4** can meet once both sides have expanded depth **2**.

Code examples:

~~~text
0->7: distance=3, meet=4
0->8: distance=4, meet=3
~~~

These two cases test stopping after the **forward half-round** and after the **backward half-round** of an alternating cycle.

## 16. Practice exercises

**Exercise 1 — Same-vertex query.** If s=t, what is the shortest distance?

*Answer:* **0**, path consists of a single state `[s]`.

**Exercise 2 — Reversed edge.** The graph has only edge 8→0. Does a path from 0 to 8 exist?

*Answer:* **No**. Edge direction does not allow 0→8.

**Exercise 3 — Symmetric distances?** In the example graph, are `dist(0,8)` and `dist(8,0)` equal?

*Answer:* **No**. They are **4** and **1** respectively, since the graph is directed.

**Exercise 4 — Why reverse the graph on the t-side?**

*Answer:* To step from state y to all **predecessors x** that can transition forward x→y. Thus `backwardDist[v]` accurately represents the distance **from v to t**.

**Exercise 5 — Meeting at a vertex.** If distF[v]=2 and distB[v]=3, how many edges long is a path through v?

*Answer:* **5**, equal to 2+3.

**Exercise 6 — Meeting across an edge.** If edge u→v exists, distF[u]=2, and distB[v]=3, how many edges long is the joined path?

*Answer:* **6**, equal to 2+1+3.

**Exercise 7 — Early stopping.** Can we expand one arbitrary vertex from s and one from t, returning the first overlap immediately, and expect optimality by default?

*Answer:* **No general guarantee**. You must expand by uniform layers as in this lesson or prove another stopping condition from distance bounds.

**Exercise 8 — Length-3 path.** Why can a length-3 path be detected after F reaches layer 2 and B reaches layer 1?

*Answer:* A vertex on the path is 2 steps from s and 1 step from t; both sides have already discovered it.

**Exercise 9 — Length-4 path.** In path 0→1→3→6→8, what is the illustrated meeting point?

*Answer:* **3**, with distF=2, distB=2, total 4.

**Exercise 10 — Why is parentB not reversed again when joining?**

*Answer:* Because when backward BFS discovers v from u, it stores `parentB[v]=u`, and the original graph has edge **v→u**. Following `parentB` from v literally walks forward toward t.

**Exercise 11 — Unreachable.** In the example graph, is there a path `0→10`?

*Answer:* **No**, because 9→10 lies in a component unreachable from 0.

**Exercise 12 — Expanded count.** Does `expanded=3/3` mean the path has six edges?

*Answer:* **No**. Those are the number of vertices popped for expansion on each side; the distance for 0→8 is only **4**.

**Exercise 13 — Auxiliary state.** If states are `(v,mask)`, is checking equal v sufficient to join?

*Answer:* **No**. You must ensure masks and all resource constraints are compatible.

**Exercise 14 — Budget.** Left half uses 3 units, right half uses 4, budget B=6. Can two halves meeting at the same position join?

*Answer:* **No**, because 3+4=7>B.

**Exercise 15 — MITM sum.** In subset sum, what is the join condition between the two halves?

*Answer:* Finding `sumLeft+sumRight==target`, not matching two states.

**Exercise 16 — Weights.** There is a 1-edge path costing 100 and a 2-edge path costing 2. Which will bidirectional BFS prefer?

*Answer:* It optimizes **edge count**, so it can pick the 1-edge path despite higher cost. To minimize cost, use an appropriate algorithm like Dijkstra for non-negative weights.

**Exercise 17 — Complexity.** On a finite graph with V vertices and E edges, what is the worst-case bound of bidirectional BFS?

*Answer:* **O(V+E)** time, O(V+E) graph storage, and O(V) query space. Its advantage usually lies in fewer actually visited states.

**Exercise 18 — Goal definition.** If goal states or their predecessors cannot be enumerated, is bidirectional search always feasible?

*Answer:* **No**. It needs a sound backward initialization and **complete, properly oriented** predecessor generation; otherwise unidirectional BFS or another method may fit better.

**Summary:** Bidirectional search splits a problem from s to t into **two properly oriented BFSs**: from s on the original graph and from t on the **reversed-edge** graph. A valid meeting point in basic shortest-path search is **a state discovered by both sides**, giving candidate length **distF+distB**. This implementation expands **one full layer per side on a uniform F–B schedule**, so the first meeting after a layer guarantees fewest steps, and the two parent tables reconstruct the s→t path in the right direction. If the problem involves extra resources, visited constraints, or heterogeneous half-states, you must design a **compatibility join condition** rather than matching position alone. Never apply BFS rules to optimize arbitrary weights, and never stop at the first intersection of an arbitrary schedule without proving optimality bounds.
