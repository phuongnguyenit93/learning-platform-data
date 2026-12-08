# The Ford–Fulkerson Method and the Impact of Path Choice

**Ford–Fulkerson** is a fundamental method for finding the **maximum flow** in a directed network with nonnegative edge capacities. The idea sounds very simple: start with 0 flow, find a path from source to sink capable of carrying additional flow, augment flow along that path, and repeat. However, one detail with a huge impact on performance is **how the augmenting path is chosen**.

This lesson belongs to the parent topic **Network Flows** in Computer Science Algorithms, focusing on **“The Ford–Fulkerson Method and the Impact of Path Choice.”** We will construct the flow model and residual graph, explain reverse edges for undoing part of an earlier decision, prove correctness via the **max-flow/min-cut** theorem, compare paths found by **DFS** with **Edmonds–Karp BFS**, analyze a concrete example where both yield the same answer yet differ in augmentation count, and build a family of examples that can force arbitrary path choice to take **2K augmentations instead of 2**.

The Java 17+ code at the end of the lesson includes both strategies, traces every path and flow increase, outputs a minimum-cut certificate, and verifies against an **exhaustive cut-enumeration** oracle over 729 capacity configurations and 1,200 pseudorandom networks.

## 1. What Is the Maximum Flow Problem?

Given a directed graph G=(V,E) with distinct **source s** and **sink t**. Each edge e=(u,v) has a **capacity c(e)≥0**. The goal is to find the maximum amount of flow that can be sent from s to t, subject to two conditions:

1. **Capacity constraint:** 0≤f(e)≤c(e), meaning on each physical edge the flow is nonnegative and does not exceed its allowed limit.
2. **Flow conservation:** at every vertex v other than s,t, total incoming flow equals total outgoing flow.

The value of a flow f equals the **net flow** leaving s: sum of f(s,v) minus sum of f(u,s). In a valid state, this value also equals the net flow entering t. A flow is not required to travel only along simple s→t paths; in general models there may also be flow circulations, even though augmenting-path algorithms starting from 0 need not deliberately create helpful cycles.

**Example network:**

~~~text
s = 0, a = 1, b = 2, t = 3

0 --4--> 1 --4--> 3
 \        |
  \       1
   \      v
    --4-->2 --4--> 3

Physical edges in order:
(0,1,4), (1,2,1), (2,3,4),
(1,3,4), (0,2,4).
~~~

We can send 4 units along 0→1→3 and 4 units along 0→2→3, totaling **8**. The sum of capacities on the two edges leaving source 0 is 4+4=8, so it cannot exceed 8. This example will show that **DFS path selection can take 4 augmentations**, while BFS needs only 2, even though both find the maximum flow 8.

## 2. What Is a Residual Graph?

Suppose physical edge u→v has capacity c and currently carries f units of flow. The *residual network* has two possible movement options:

~~~text
u -> v has forward residual capacity = c - f.
v -> u has backward residual capacity = f.
~~~

The forward arc allows **sending more flow** on the original edge. The backward arc allows **retracting part of the previously sent flow**, meaning undoing an old decision to open up a different distribution path. Initially f=0, so the forward arc has residual c and the backward arc has residual 0.

For example, physical edge 1→2 has c=1. After sending 1 unit from 1 to 2, forward arc 1→2 has residual 0 and backward arc 2→1 has residual 1. An augmenting path can now **go 2→1 on the backward arc** to cancel the 1 unit that previously went 1→2. This is **not a new edge** in the input: it represents the ability to undo flow.

**Rule:** every path search must run on the **current residual graph**, not only on original edges and not only on original edges with remaining capacity. Without backward arcs, a poor early choice can cause the algorithm to falsely believe no paths to t remain even though flow could be rearranged.

## 3. How to Represent Forward and Backward Arcs

For each physical edge InputEdge(u,v,c), create **two residual arc objects**:

~~~text
forward:  from=u, to=v, residual=c
backward: from=v, to=u, residual=0

forward.reverse = backward
backward.reverse = forward
~~~

If we traverse a residual arc a in the chosen direction and augment by Δ, update:

~~~text
a.residual -= Δ
a.reverse.residual += Δ
~~~

Thanks to the `reverse` pointer pointing to the **exact paired counterpart arc**, the algorithm makes no mistakes when the input contains:

- **Parallel edges:** multiple edges u→v with distinct IDs; each edge has its own residual arc pair.
- **Opposing real edges:** input simultaneously has u→v and v→u; these two real edges still get **two independent residual pairs**, never mixing the virtual backward arc of the first edge with the real forward arc of the second edge.
- **Self-loops:** edge u→u may appear in the input; it does not help increase s→t flow along a simple path, yet its two arcs are still paired properly. The Java program keeps the two objects separate and uses `visited` during path search so it never loops through the same vertex.

Ensuring every arc knows its exact reverse partner makes each path-edge update **O(1)**, regardless of edge order in adjacency lists.

## 4. Augmenting Paths and Bottleneck Capacity

An **augmenting path P** is a path from s to t in the residual graph on which all arcs have **positive** residual. The amount that can be augmented without violating capacity is:

~~~text
Δ = min(residual(e)) for e on P.
~~~

The value Δ is called the **bottleneck** capacity. We decrease the residual of each arc on the path by Δ and increase the residual of its corresponding reverse arc by Δ. As a result, **the network's total flow value increases by exactly Δ**.

In the example 0→1→2→3 with capacities 4,1,4, we get Δ=min(4,1,4)=1. After that augmentation:

~~~text
Residual 0->1 decreases from 4 to 3.
Residual 1->2 decreases from 1 to 0.
Residual 2->3 decreases from 4 to 3.

Reverse arcs 1->0, 2->1, 3->2 increase by 1.
Flow value increases from 0 to 1.
~~~

The path's bottleneck determines the augmentation amount, not the number of edges on the path. A very short path may be pinched by a tiny capacity, while a path with many edges may carry a large amount; **BFS picks the fewest edges**, not necessarily the largest bottleneck.

## 5. The General Ford–Fulkerson Algorithm

Pseudocode:

~~~text
Initialize f(e)=0 for every original edge e.
Build residual graph with forward residual=c and backward residual=0.

repeat:
    P = find an s -> t path using only residual arcs with residual>0
    if no P exists: stop
    Δ = min residual of the arcs on P
    for each arc a in P:
        a.residual -= Δ
        a.reverse.residual += Δ
    total flow value += Δ

Result: flow value and final residual graph.
~~~

Key point: **Ford–Fulkerson does not specify how P is chosen**. It is an algorithmic *method*. We may use DFS to find an arbitrary path, BFS to find a shortest path by edge count, or another valid strategy. **Correctness upon termination when no augmenting path remains** does not depend on which paths were chosen, whereas **the number of augmentations and termination guarantees** can depend heavily on that choice and the capacity type.

Do not confuse the name **Ford–Fulkerson** with **Edmonds–Karp**: Edmonds–Karp is the specific variant that always chooses augmenting paths using **BFS** in the residual graph.

## 6. Why Does Path Augmentation Preserve Flow Validity?

Consider one augmentation of Δ along a residual s→t path. For each physical edge, a forward arc corresponds to **increasing f** and a backward arc corresponds to **decreasing f**. Since Δ does not exceed the residual of any arc on the path, the new values stay within [0,c]:

- If traversing a forward arc, Δ≤c−f so f+Δ≤c.
- If traversing a backward arc, Δ≤f so f−Δ≥0.

At every **internal vertex of the path**, the path enters with Δ along one arc and exits with Δ along the next arc. Even though those arcs may be backward arcs of original edges, the change in **net flow** at the vertex is 0. Hence flow conservation is unbroken.

At s, net outflow increases by Δ; at t, net inflow increases by Δ. Thus the flow value increases by a positive Δ. Initialization f=0 is valid; augmentation preserves validity; therefore **every state during execution is a feasible flow**.

This is the foundational invariant used in proving maximum-flow algorithms correct.

## 7. Tracing the Example with DFS-first

On the four-vertex network in Section 1, if adjacency lists preserve input edge order and DFS explores in that order, the augmenting paths found are:

| Step | DFS augmenting path | Δ | Cumulative flow |
| ---: | --- | ---: | ---: |
| 1 | 0→1→2→3 | 1 | 1 |
| 2 | 0→1→3 | 3 | 4 |
| 3 | 0→2→1→3 | 1 | 5 |
| 4 | 0→2→3 | 3 | 8 |

Step 1 goes through the narrow edge 1→2 of capacity 1, augmenting by only 1 even though the outer routes all have capacity 4. Step 2 uses the remaining 3 units on 0→1, leaving residual 1 on edge 1→3.

Step 3 uses path **0→2→1→3**, where arc **2→1 is the backward residual arc** of original edge 1→2. Shifting 1 unit across this arc **cancels the earlier 1→2 flow**. The net effect adjusts the flow to use the optimal routes 0→1→3 and 0→2→3.

Step 4 pushes the final 3 units along 0→2→3. The final total is **8**, yet it took **4 augmentations**. From here, no residual path remains from s=0 to t=3.

**Note:** the first DFS path depends on adjacency order; changing the edge order can yield a different augmentation sequence and step count. The code does not claim “DFS always takes four steps” under every representation of the same network.

## 8. Same Network, BFS Takes Only Two Steps

If we use **BFS** on the residual graph, the augmenting path first found has the fewest edges. On the first step, the network has 2-edge paths:

~~~text
0 -> 1 -> 3, bottleneck=4.
0 -> 2 -> 3, bottleneck=4.
~~~

BFS can pick 0→1→3 first, sending 4; next step it picks 0→2→3, sending 4. Then:

| Step | BFS path | Δ | Cumulative flow |
| ---: | --- | ---: | ---: |
| 1 | 0→1→3 | 4 | 4 |
| 2 | 0→2→3 | 4 | 8 |

Both DFS and BFS **return 8** and certify a minimum cut of capacity 8. The difference lies in the **number of augmentations** (DFS 4, BFS 2) and the increment per path.

BFS chooses a **shortest path by edge count**, not by path weight, total capacity, or bottleneck. Fewest-edge paths work well to bound the augmentation count under Edmonds–Karp theory, though there is no theorem claiming BFS always achieves the **strict minimum possible number of augmentations** on every network.

## 9. Backward Edges Are an Undo Mechanism, Not a Flaw

In the example, original edge 1→2 starts with c=1, f=0. After step 1 (0→1→2→3):

~~~text
On original edge 1->2:
    f = 1.
    forward residual(1->2) = 0.
    backward residual(2->1) = 1.
~~~

At step 3, arc 2→1 is used with Δ=1. Updates:

~~~text
backward residual(2->1): 1 -> 0.
forward residual(1->2):  0 -> 1.
original flow 1->2:      1 -> 0.
~~~

Without creating arc 2→1 or if searching through it were forbidden, we might fail to see a valid way to **reallocate flow** to reach the optimal value. This is an essential feature of Ford–Fulkerson, not “going against network direction” in physical reality.

With two real opposing physical edges, keep them distinct: a residual arc 2→1 may be the **forward arc** of a real edge 2→1, or the **backward arc** belonging to a real edge 1→2. Only operating on the right forward/reverse pair of each original edge preserves update integrity.

## 10. A Family of Examples: Bad Path Choice Can Take 2K Steps

Consider a network with four vertices s,a,b,t and edges:

~~~text
s -> a: K
s -> b: K
a -> t: K
b -> t: K
a -> b: 1

K is a positive integer.
~~~

The two short paths s→a→t and s→b→t each carry K. Picking them finishes in just **2 augmentations**, for a total of 2K.

Yet **a valid but terrible path-selection strategy** could do:

~~~text
Odd step:  s -> a -> b -> t, Δ=1.
Even step: s -> b -> a -> t, Δ=1,
           using backward residual arc b->a of original edge a->b.

Repeat this pair of steps K times.
Total augmentations = 2K.
Final flow value = 2K.
~~~

After each pair of steps, flow across a→b is canceled back to 0, while the capacities on the four outer edges each decrease by 1. Thus the same zigzag choice can repeat K times. For K=1,000,000, the bad strategy creates **2,000,000 augmentations**, despite a trivial two-path solution.

**This illustrates Ford–Fulkerson's freedom in path choice**, not a claim that a specific DFS under every adjacency order will automatically produce this exact worst-case sequence. It explains why looking only at n,m does not allow concluding that an arbitrary-path version runs in polynomial time in input length.

## 11. Implementing DFS Path Search: Simple, Yet Edge Order Matters

One path-selection variant is depth-first search **DFS** on the residual graph, traversing only arcs with residual>0. When visiting vertex v:

~~~text
visited[v] = true
for each residual arc a: v -> w in adjacency order:
    if a.residual <= 0 or visited[w]: skip
    record parentArc[w] = a
    recurse into w
    if sink found: stop and trace back
~~~

DFS is easy to implement; however, the chosen path depends on arc ordering, including reverse arcs inserted during network construction. Smaller vertex indices are **not necessarily** visited first unless the author deliberately sorts adjacency lists.

The Java code uses **iterative DFS with a stack and nextNeighbor[v]** to simulate recursive DFS, avoiding `StackOverflowError` on networks with long paths. Each path search creates a **fresh** `visited` array. You must not reuse an old `visited` array across augmentations because residual capacities change, and a vertex previously unreachable from s can become reachable after flow adjustments.

Exhausting all DFS possibilities without reaching t means **no augmenting path remains** in the current residual graph. Do not rerun from the same state hoping to “get lucky next time”: the optimality stopping condition has been reached.

## 12. Edmonds–Karp: BFS Finds Shortest Paths by Edge Count

Replace DFS with **BFS** on the residual graph. Initialize the queue with s, mark visited[s], then expand residual arcs with positive residual. When t is first encountered, `parentArc` reconstructs an augmenting path with the fewest edges.

This provides a strong performance guarantee: the edge count on the augmenting path chosen by BFS is **non-decreasing** over augmentations. After a residual arc saturates and is later reused in the same direction on a subsequent augmenting path, the path length from s to that arc's tail must increase enough that this event cannot repeat too often.

Standard analysis shows **each residual arc can be critical only O(V) times** in the appropriate sense, so the total number of augmentations is **O(VE)**, where V=n and E=m are the numbers of vertices and original edges. Each BFS over adjacency lists takes O(V+E), analyzed as O(E) on the useful connected portion under standard conventions; the well-known consequence is **Edmonds–Karp O(VE²) time**, independent of the numerical magnitudes of capacities.

This variant has a **polynomial guarantee** even when capacities are huge or are valid real numbers under exact arithmetic. The Java code uses `long`, so it does not handle reals directly and actively checks for overflow.

## 13. Analyzing DFS Ford–Fulkerson with Integer Capacities

Suppose all capacities are **nonnegative integers** and we start from integral 0 flow. After every augmentation, all residuals remain integral, so bottleneck Δ is a **positive integer** and thus at least 1.

If the maximum flow value is F (an integer), the total number of augmentations **cannot exceed F** because each step increases the flow value by at least 1. If each path search and update takes O(V+E), we get the bound:

~~~text
Arbitrary-path Ford–Fulkerson with integer capacities:
  augmentations <= F.
  time O((V+E) * F).

When considering only the useful connected component, often written O(E*F).
~~~

This bound is **pseudo-polynomial**: F can be enormous while the bit length representing F grows only as log F. For example, K=1,000,000 can be written in very few digits, yet the zigzag strategy above takes O(K) augmentations.

If all capacities are rational, one can multiply by a common denominator to analyze in integer form, though that common denominator may be huge relative to input size. With **irrational** capacities, arbitrary-path Ford–Fulkerson can have **nonterminating** augmentation sequences in exact real arithmetic; hence termination cannot be proved merely by “augmenting paths are always positive.” Edmonds–Karp fixes the **path-choice** issue with a polynomial augmentation bound.

## 14. Why Can't We Compute Correctly by Forbidding Backward Arcs?

Revisit the earlier choice 0→1→2→3. If we only traverse **original forward edges with remaining capacity**, after some poor choices, the flow sitting on edge 1→2 cannot be undone, and compensating paths needed to redistribute flow may be blocked.

The residual model is designed to capture **all local modifications that still yield a valid flow**. Any residual path (including backward arcs) transforms a feasible flow into another feasible flow of strictly larger value. Dropping backward arcs amounts to discarding valid transitions, so stopping when “no forward path exists” is **not equivalent** to Ford–Fulkerson optimality.

To prove optimality, you must confirm **no s→t path remains in the full residual graph** — both forward residual arcs and backward residual arcs.

## 15. Max-Flow/Min-Cut Theorem and Result Certificate

An **s–t cut** partitions V into S and T=V\S such that s∈S and t∈T. **Cut capacity**:

~~~text
capacity(S,T) = Σ capacity(u,v),
                  with u in S, v in T.
~~~

Count only **directed original edges going from S to T**; do not add edges going T→S when computing directed cut capacity. Every feasible flow has value **at most capacity(S,T)** for every cut, because net flow across the cut equals total S→T flow minus T→S flow.

After the algorithm terminates, let S be the set of vertices still **reachable from s via residual arcs with positive residual**. Since no residual s→t path remains, t is not in S. Every residual arc leaving S must have residual 0.

For each original edge u→v from S to T, its forward residual is 0, so flow on that edge is **saturated: f=c**. For each original edge from T back to S, its backward residual going from S to T is 0, so flow on the original edge must be **0**. Therefore the net flow across the cut equals the exact sum of capacities of S→T edges:

~~~text
value(flow) = capacity(S,T).
~~~

We now have a feasible flow achieving the **upper bound over all feasible flows**, so it is a **maximum flow**; and the cut is a **minimum cut**. This is the core of the **max-flow/min-cut** theorem and explains why the stopping condition **no augmenting path remains** is exact.

## 16. Extracting the Cut After Running

After finding the maximum flow:

1. From s, run BFS/DFS along **residual arcs with residual>0**.
2. Record the set S of all reachable vertices.
3. Ensure t is not in S.
4. Scan the **input physical edge list**; if edge u→v has u∈S, v∉S, add its capacity.
5. Verify the computed cut capacity equals `maxFlow`.

In the example network, after reaching flow=8, both 0→1 and 0→2 are saturated, so only source 0 is reachable from 0 in the residual graph:

~~~text
S = {0}, T = {1,2,3}.

Cut edges going S -> T:
0 -> 1, capacity 4.
0 -> 2, capacity 4.

capacity(S,T) = 4+4=8=maxFlow.
~~~

Checking both `maxFlow` and `cutCapacity` yields an **optimality certificate** independent of augmenting-path order, and the program prints them along with the source-side vertex set.

## 17. Notes on Parallel Edges, Bidirectional Edges, and Self-Loops

Although the main example has only five edges with distinct endpoints, a general implementation must preserve **each physical edge**:

- **Parallel edges u→v:** each capacity must be summed properly when computing the cut; each edge gets its own residual pair.
- **Both physical edges u→v and v→u:** never let a virtual backward arc double as a real opposing edge; each edge can simultaneously carry its own flow in its own direction.
- **Self-loop u→u:** never crosses from S to T because both endpoints are always on the same side, so it contributes no cut capacity. With simple-path search, a self-loop creates no useful s→t augmenting path.
- **Capacity=0 edge:** keeping it in the input list is fine, but path search must skip arcs with residual≤0.
- **Source or sink with edges entering s or leaving t:** the net flow definition still holds; no need to ban edges into s or out of t. Augmenting paths on the residual graph remain valid.

When building the graph, the Java code pairs two Arc objects via `reverse` pointers, handling all these cases regardless of whether endpoints coincide.

## 18. Integer Overflow and the Cost of Storing All Augmenting Paths

Java uses **`long`** for capacities, because total flow can exceed the `int` limit. On every update, the code uses `Math.addExact` for total flow and increasing residual capacity. If a sum exceeds the `long` limit, the program throws `ArithmeticException` instead of silently wrapping to a negative number that looks valid. For data with huge bounds, ensure the maximum total fits, or use `BigInteger` in a dedicated implementation.

The code stores the full **`List<Step>`** of all augmenting paths for pedagogical explanation and printing. Recording the trace can cost up to O(A·V), where A is the number of augmentations, since each path has up to V vertices. This is an **optional demo cost**, not a mandatory part of Ford–Fulkerson or Edmonds–Karp. In large-scale systems, keep only the final flow value and cut certificate, or bound logging, to avoid excessive memory usage.

A `Network` instance after calling `solve` has **mutated residual state**. To compare two strategies independently, you must **construct two fresh `Network` instances from the same original edge list**. The demo code does this via `build`; calling `solve` twice on an already-used instance does not run two experiments from the same starting point.

## 19. Java 17+: Implementing Both DFS-first and Edmonds–Karp

File **FordFulkersonPathChoice.java** provides:

- `InputEdge(from,to,capacity)`: a directed physical edge.
- `Network.addEdge`: creates forward and backward residual arcs, linking them directly.
- `Network.solve(s,t,Choice.DFS_FIRST)`: selects augmenting paths via iterative DFS with adjacency pointers, sensitive to arc order.
- `Network.solve(s,t,Choice.BFS_SHORTEST)`: selects shortest paths by **residual edge count** via BFS — the Edmonds–Karp variant.
- `Step(vertices,increase)`: augmenting path and bottleneck per step.
- `Result(maxFlow,minCut,sourceSide,steps)`: max flow value, cut capacity, source side, and trace.
- `enumerateMinCut`: brute-force oracle over all s–t partitions on small graphs, independent of augmenting-path algorithms.
- `verify`: exhaustive capacity assignments, seeded random directed graphs, large capacities, and invalid inputs.

**Contract:** network has n≥2 vertices numbered 0..n−1, s≠t, nonnegative `long` capacities, and parallel/opposing/self-loop edges are allowed. For networks with no path from s to t, the answer is flow=0. Call `solve` on a **fresh `Network`** for each experiment; this method mutates residuals in-place. Do not use negative capacities to simulate backward arcs; backward arcs acquire positive residual **dynamically during the algorithm** once flow passes through an original edge.

DFS uses an iterative stack rather than recursion; BFS uses `ArrayDeque`. The implementation requires a valid `Choice`, rejecting `source==sink` and out-of-range vertex indices. On large networks needing speed beyond Edmonds–Karp, explore Dinic's algorithm with **level graphs and blocking flows**; that is a distinct algorithm, not just swapping DFS for BFS once.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;

public final class FordFulkersonPathChoice {
    public enum Choice { DFS_FIRST, BFS_SHORTEST }
    public record InputEdge(int from, int to, long capacity) { }
    public record Step(List<Integer> vertices, long increase) {
        public Step {
            vertices = List.copyOf(vertices);
            if (increase <= 0) throw new IllegalArgumentException("nonpositive increase");
        }
    }
    public record Result(long maxFlow, long minCut,
                         boolean[] sourceSide, List<Step> steps) {
        public Result {
            sourceSide = sourceSide.clone();
            steps = List.copyOf(steps);
        }
        @Override public boolean[] sourceSide() { return sourceSide.clone(); }
    }
    private static final class Arc {
        final int from;
        final int to;
        long residual;
        Arc reverse;
        Arc(int from, int to, long residual) {
            this.from = from;
            this.to = to;
            this.residual = residual;
        }
    }
    public static final class Network {
        private final int n;
        private final List<List<Arc>> adjacency;
        private final List<InputEdge> originals = new ArrayList<>();
        public Network(int n) {
            if (n < 2) throw new IllegalArgumentException("n must be >= 2");
            this.n = n;
            adjacency = new ArrayList<>();
            for (int i = 0; i < n; i++) adjacency.add(new ArrayList<>());
        }
        public void addEdge(int from, int to, long capacity) {
            if (from < 0 || from >= n || to < 0 || to >= n || capacity < 0) {
                throw new IllegalArgumentException("invalid directed edge");
            }
            Arc forward = new Arc(from, to, capacity);
            Arc backward = new Arc(to, from, 0);
            forward.reverse = backward;
            backward.reverse = forward;
            adjacency.get(from).add(forward);
            adjacency.get(to).add(backward);
            originals.add(new InputEdge(from, to, capacity));
        }
        private boolean findDfs(int source, int sink, Arc[] parent) {
            boolean[] visited = new boolean[n];
            int[] next = new int[n];
            ArrayDeque<Integer> stack = new ArrayDeque<>();
            visited[source] = true;
            stack.push(source);
            while (!stack.isEmpty()) {
                int u = stack.peek();
                if (u == sink) return true;
                if (next[u] == adjacency.get(u).size()) {
                    stack.pop();
                    continue;
                }
                Arc arc = adjacency.get(u).get(next[u]++);
                if (arc.residual > 0 && !visited[arc.to]) {
                    visited[arc.to] = true;
                    parent[arc.to] = arc;
                    stack.push(arc.to);
                }
            }
            return false;
        }
        private boolean findBfs(int source, int sink, Arc[] parent) {
            boolean[] visited = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.add(source);
            visited[source] = true;
            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (Arc arc : adjacency.get(u)) {
                    if (arc.residual <= 0 || visited[arc.to]) continue;
                    visited[arc.to] = true;
                    parent[arc.to] = arc;
                    if (arc.to == sink) return true;
                    queue.add(arc.to);
                }
            }
            return false;
        }
        private boolean[] reachable(int source) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[source] = true;
            queue.add(source);
            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (Arc arc : adjacency.get(u)) {
                    if (arc.residual > 0 && !seen[arc.to]) {
                        seen[arc.to] = true;
                        queue.add(arc.to);
                    }
                }
            }
            return seen;
        }
        public Result solve(int source, int sink, Choice choice) {
            if (source < 0 || source >= n || sink < 0 || sink >= n
                    || source == sink || choice == null) {
                throw new IllegalArgumentException("invalid terminals/choice");
            }
            long flow = 0;
            List<Step> trace = new ArrayList<>();
            while (true) {
                Arc[] parent = new Arc[n];
                boolean found = choice == Choice.DFS_FIRST
                        ? findDfs(source, sink, parent)
                        : findBfs(source, sink, parent);
                if (!found) break;
                long delta = Long.MAX_VALUE;
                ArrayList<Integer> route = new ArrayList<>();
                int at = sink;
                route.add(at);
                while (at != source) {
                    Arc e = parent[at];
                    if (e == null || e.residual <= 0) {
                        throw new AssertionError("invalid augmenting path");
                    }
                    delta = Math.min(delta, e.residual);
                    at = e.from;
                    route.add(at);
                }
                Collections.reverse(route);
                long newFlow = Math.addExact(flow, delta);
                for (int v = sink; v != source; ) {
                    Arc e = parent[v];
                    e.residual -= delta;
                    e.reverse.residual =
                            Math.addExact(e.reverse.residual, delta);
                    v = e.from;
                }
                flow = newFlow;
                trace.add(new Step(route, delta));
            }
            boolean[] sourceSide = reachable(source);
            long cutCapacity = 0;
            for (InputEdge e : originals) {
                if (sourceSide[e.from()] && !sourceSide[e.to()]) {
                    cutCapacity = Math.addExact(cutCapacity, e.capacity());
                }
            }
            if (sourceSide[sink] || cutCapacity != flow) {
                throw new AssertionError("max-flow/min-cut invariant broken");
            }
            return new Result(flow, cutCapacity, sourceSide, trace);
        }
    }

    private static Network build(int n, List<InputEdge> edges) {
        Network network = new Network(n);
        for (InputEdge e : edges) {
            network.addEdge(e.from(), e.to(), e.capacity());
        }
        return network;
    }

    private static long enumerateMinCut(int n, List<InputEdge> edges,
                                        int source, int sink) {
        long optimum = Long.MAX_VALUE;
        for (int mask = 0; mask < (1 << n); mask++) {
            if ((mask & (1 << source)) == 0 ||
                    (mask & (1 << sink)) != 0) continue;
            long sum = 0;
            for (InputEdge e : edges) {
                boolean fromInside = (mask & (1 << e.from())) != 0;
                boolean toInside = (mask & (1 << e.to())) != 0;
                if (fromInside && !toInside) {
                    sum = Math.addExact(sum, e.capacity());
                }
            }
            optimum = Math.min(optimum, sum);
        }
        return optimum;
    }

    private static void check(int n, List<InputEdge> edges) {
        long expected = enumerateMinCut(n, edges, 0, n - 1);
        for (Choice choice : Choice.values()) {
            Result result = build(n, edges).solve(0, n - 1, choice);
            if (result.maxFlow() != expected || result.minCut() != expected) {
                throw new AssertionError("incorrect flow " + choice + ": " + edges);
            }
            long added = 0;
            for (Step step : result.steps()) {
                if (step.vertices().size() < 2 ||
                        step.vertices().get(0) != 0 ||
                        step.vertices().get(step.vertices().size() - 1) != n - 1 ||
                        step.increase() <= 0) {
                    throw new AssertionError("bad augmenting-path trace");
                }
                added = Math.addExact(added, step.increase());
            }
            if (added != expected) {
                throw new AssertionError("augmentation sum mismatch");
            }
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException correct) {
            return;
        }
        throw new AssertionError("invalid arguments accepted");
    }

    private static void verify() {
        InputEdge[] arcs = {
                new InputEdge(0, 1, 0), new InputEdge(1, 3, 0),
                new InputEdge(0, 2, 0), new InputEdge(2, 3, 0),
                new InputEdge(1, 2, 0), new InputEdge(2, 1, 0)
        };
        int exhaustive = 0;
        for (int code = 0; code < 729; code++) {
            int rest = code;
            List<InputEdge> edges = new ArrayList<>();
            for (InputEdge arc : arcs) {
                int capacity = rest % 3;
                rest /= 3;
                edges.add(new InputEdge(arc.from(), arc.to(), capacity));
            }
            check(4, edges);
            exhaustive++;
        }
        Random random = new Random(3302026L);
        int seeded = 0;
        for (int n = 2; n <= 7; n++) {
            for (int trial = 0; trial < 200; trial++) {
                List<InputEdge> edges = new ArrayList<>();
                int m = random.nextInt(2 * n + 4);
                for (int j = 0; j < m; j++) {
                    edges.add(new InputEdge(random.nextInt(n),
                            random.nextInt(n), random.nextInt(13)));
                }
                check(n, edges);
                seeded++;
            }
        }
        check(4, List.of(new InputEdge(0, 1, 1_000_000_000L),
                         new InputEdge(1, 3, 1_000_000_000L),
                         new InputEdge(0, 2, 1_000_000_000L),
                         new InputEdge(2, 3, 1_000_000_000L)));
        expectInvalid(() -> new Network(1));
        expectInvalid(() -> new Network(2).addEdge(-1, 1, 1));
        expectInvalid(() -> new Network(2).addEdge(0, 2, 1));
        expectInvalid(() -> new Network(2).addEdge(0, 1, -1));
        expectInvalid(() -> new Network(2).solve(0, 0, Choice.BFS_SHORTEST));
        expectInvalid(() -> new Network(2).solve(0, 1, null));
        Network sample = new Network(2);
        sample.addEdge(0, 1, 1);
        sample.solve(0, 1, Choice.BFS_SHORTEST);
        boolean[] copy = sample.reachable(0);
        if (copy[0] != true) throw new AssertionError("residual-side issue");
        System.out.println("Exhaustive capacity assignments: " + exhaustive + " PASS");
        System.out.println("Seeded flow networks: " + seeded + " PASS");
        System.out.println("Large capacities, loops, parallel edges: PASS");
        System.out.println("Invalid-input checks: PASS");
    }

    private static void print(String title, Result result) {
        System.out.println(title + " maxFlow=" + result.maxFlow()
                + ", minCut=" + result.minCut()
                + ", augmentations=" + result.steps().size());
        for (Step step : result.steps()) {
            System.out.println("  path=" + step.vertices()
                    + " delta=" + step.increase());
        }
        List<Integer> side = new ArrayList<>();
        boolean[] in = result.sourceSide();
        for (int i = 0; i < in.length; i++) {
            if (in[i]) side.add(i);
        }
        System.out.println("  Source-side min-cut=" + side);
    }

    public static void main(String[] args) {
        List<InputEdge> sample = List.of(
                new InputEdge(0, 1, 4),
                new InputEdge(1, 2, 1),
                new InputEdge(2, 3, 4),
                new InputEdge(1, 3, 4),
                new InputEdge(0, 2, 4));
        print("DFS-first", build(4, sample).solve(
                0, 3, Choice.DFS_FIRST));
        print("BFS-shortest", build(4, sample).solve(
                0, 3, Choice.BFS_SHORTEST));
        verify();
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac FordFulkersonPathChoice.java
java FordFulkersonPathChoice
~~~

**Exact stdout of the standalone Java program:**

~~~text
DFS-first maxFlow=8, minCut=8, augmentations=4
  path=[0, 1, 2, 3] delta=1
  path=[0, 1, 3] delta=3
  path=[0, 2, 1, 3] delta=1
  path=[0, 2, 3] delta=3
  Source-side min-cut=[0]
BFS-shortest maxFlow=8, minCut=8, augmentations=2
  path=[0, 1, 3] delta=4
  path=[0, 2, 3] delta=4
  Source-side min-cut=[0]
Exhaustive capacity assignments: 729 PASS
Seeded flow networks: 1200 PASS
Large capacities, loops, parallel edges: PASS
Invalid-input checks: PASS
~~~

Checking the log lines: DFS-first uses four paths with Δ=1,3,1,3; BFS-shortest uses two paths with Δ=4,4. Both return maxFlow=8 and minCut=8. DFS path 0→2→1→3 uses **backward residual arc** 2→1 to cancel flow previously sent across original edge 1→2.

## 20. Exhaustive Test Suite of 729 Configurations

To avoid testing only a single example, the code tests a network family with four vertices s=0, a=1, b=2, t=3 and six directed edge types:

~~~text
0->1, 1->3, 0->2, 2->3, 1->2, 2->1.
~~~

Each of the six edges takes capacity in {0,1,2}. Total number of capacity assignments:

~~~text
3^6 = 729 networks.
~~~

Each network is solved by **both strategies on two separate Network instances**, then compared against an oracle that iterates over **every vertex set S containing s and excluding t**, summing capacities of edges going from S to the complement. The cut with smallest capacity is the theoretical upper bound and by the max-flow/min-cut theorem equals max flow.

The suite verifies three independent equalities:

~~~text
DFS.maxFlow == BFS.maxFlow == minCutOracle.
result.minCut == minCutOracle.
Sum of all bottlenecks in trace == maxFlow.
~~~

The assignments cover disconnected cases, capacity 0, competing paths, opposing real edge pairs, and cases where augmentation orders differ.

## 21. Seeded Test Suite of 1,200 Networks and Boundary Checks

The code uses `Random` with seed 3302026, generating **200 networks** for each n from **2 to 7**, totaling 6×200=1,200 networks. Each network has a random edge count in [0,2n+3], independently sampled endpoints, and integer capacities from 0 to 12. Thanks to independent endpoint sampling, the data can include **self-loops, parallel edges, opposing edges**, capacity-0 edges, or multiple components not connected to t.

For each network, the program runs DFS/BFS, checks against the cut-enumeration oracle, and verifies both minCut certificates. There is also a network with capacity **1,000,000,000** per branch, yielding total flow 2,000,000,000, confirming the code does not assume small capacities or cap step sizes at an arbitrary constant.

Inputs rejected in the test suite include n<2, negative/out-of-range endpoints, negative capacities, s=t, and null `Choice`. These are demo API decisions, not mathematical restrictions of every max-flow problem formulation.

**The total number of networks cross-checked against the oracle is 729+1,200=1,929**, not counting manual examples and edge-case tests. PASS on this test domain does not replace a general proof, but helps catch bugs in reverse arcs, visited handling, path search, and cut-capacity summation.

## 22. Comparison of Ford–Fulkerson and Variants

| Approach | How Augmenting Path Is Chosen | Guarantees and Notes |
| --- | --- | --- |
| General Ford–Fulkerson | Any valid residual s→t path | Correct when stopping with no path; can be very slow or nonterminating with irrational capacities and poor choices |
| DFS-first | A path found by DFS | Easy to implement; depends on adjacency order, pseudo-polynomial bound for integer capacities |
| Edmonds–Karp | BFS, fewest **residual arcs** | Guarantees O(VE²) under standard analysis, independent of capacity values |
| Dinic | BFS builds level graph, then blocking flow | Stronger method for many problem classes; not identical to one BFS per single path |
| Push–relabel | Maintains preflow and pushes along local residual | Outside the direct augmenting-path family; useful for large max flows |

If a task asks to **explain the principles** or handle small networks, DFS Ford–Fulkerson is very transparent. When an augmenting-path variant with polynomial performance guarantees is needed, prefer **Edmonds–Karp**. At larger scales, consider **Dinic** or other advanced methods, but first master the residual graph and reverse edges.

## 23. Common Mistakes

1. **Building only forward arcs**, forgetting backward arcs; cannot readjust already-sent flow.
2. **Treating backward arcs as real original edges** and mistakenly adding them when computing cut capacity.
3. **Using a physical opposing edge as another edge's reverse arc** when the input is bidirectional.
4. **Not checking `residual>0`** during path search, traversing arcs with no remaining capacity.
5. **Using total or average capacity** instead of the minimum bottleneck along the path.
6. **Forgetting to decrease forward residual when increasing backward residual**; breaks the f-and-capacity relation.
7. **Increasing only the backward arc without decreasing the traversed arc**, breaking flow conservation.
8. **Not resetting `visited`** for each new path search after the residual graph changes.
9. **Assuming BFS always picks the path with largest Δ**: BFS minimizes edge count, not maximizes bottleneck.
10. **Assuming DFS always takes the same number of augmentations** regardless of input edge order.
11. **Omitting the distinct source/sink check**, leaving an empty s=t path ambiguous.
12. **Assuming augmentation count depends solely on V,E** for arbitrary-path Ford–Fulkerson with integer capacities.
13. **Using `double` with unchecked `residual>0`**: floating-point errors can create phantom paths or arithmetic loops. A clear numeric contract is needed.
14. **Using `int` for large total flow** even if individual capacities fit in `int`.
15. **Not preserving each parallel edge** and mistakenly keeping a single capacity for the vertex pair.
16. **Computing `minCut` from residual arcs**, whereas cut capacity comes from **original edges** with u∈S,v∉S.
17. **Adding T→S edges into cut capacity**: directed cut capacity counts only S→T.
18. **Calling `solve` twice on the same `Network` to compare DFS/BFS** without reinitializing residuals.
19. **Storing unbounded augmenting-path traces on huge networks** without accounting for O(A·V) memory.
20. **Stopping when one strategy fails to find a path due to a traversal bug**, without checking reachability and the min-cut theorem.
21. **Not testing networks with maxFlow=0** or multiple throttled residual paths.
22. **Confusing Edmonds–Karp with running BFS once**: BFS must rerun after every residual update.

## 24. Practice Exercises

**Exercise 1 — Hand trace:** on network (0,1,4),(1,2,1),(2,3,4),(1,3,4),(0,2,4), compute residuals before and after path 0→1→2→3. Determine the capacity of backward arc 2→1 and continue with the remaining DFS paths.

**Exercise 2 — Two strategies:** for the same network, list augmenting paths and bottlenecks if each step uses BFS by edge count. Compare augmentation count against DFS and verify both yield 8.

**Exercise 3 — Canceling flow:** suppose initially f(1,2)=1 in the sample network. Explain why traversing residual arc 2→1 with Δ=1 is equivalent to setting f(1,2)=0, not creating a real new 2→1 edge.

**Exercise 4 — Bad path choice:** with edges s→a=K, a→t=K, s→b=K, b→t=K, and a→b=1, show two short paths give 2K flow in two steps, whereas a zigzag sequence can take 2K steps of 1 unit each.

**Exercise 5 — Max-flow/min-cut:** after max flow on the sample network, compute the set S reachable via residual>0, list original S→T edges, and compare `cutCapacity` with `maxFlow`.

**Exercise 6 — Brute-force oracle:** write a function enumerating 2^V sets S for n≤7, computing the capacity of every s–t cut. Compare against DFS/BFS Ford–Fulkerson across all 0,1,2 capacities of a small network.

**Exercise 7 — Multigraph:** given two physical edges 0→1 with capacities 2 and 3, one edge 1→0 capacity 4, and 1→2 capacity 6. Build each Arc/Arc.reverse pair, find maxFlow 0→2, and explain why all 1→0 arcs cannot be collapsed as the reverse of a single object.

**Exercise 8 — Zero-capacity edges and self-loops:** add 0→0 capacity 100, 1→1 capacity 50, and a 0→1 edge of capacity 0 to a network. Do they help increase flow value 0→t? Check `visited`/residual rules and cut capacity.

**Exercise 9 — Pseudo-polynomial bound:** explain why O(EF) can be large even when E is small and F is stored in O(log F) bits. Point out the advantage of O(VE²) with BFS under huge capacities.

**Exercise 10 — Production implementation:** remove storing all `Step` entries from the solver to return only `maxFlow`, `minCut`, and `sourceSide`; compare memory on large networks. Keep the reverse-arc updates and min-cut certificate.
