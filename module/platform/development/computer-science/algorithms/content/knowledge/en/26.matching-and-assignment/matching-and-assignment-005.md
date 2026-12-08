# Reducing Bipartite Matching to Network Flow

The **bipartite matching** problem arises when assigning people to jobs, students to projects, machines to tasks, or staff to shifts. Each object on the **left side** can choose at most one compatible object on the **right side**, and vice versa. The fundamental goal is to select **as many valid pairs as possible**. A very important approach is to **transform the matching problem into a flow network with unit capacities**, and then find a maximum flow.

This lesson belongs to the **Matching and Assignment** group in Computer Science Algorithms, focusing specifically on **"Reducing Bipartite Matching to Network Flow"**. It explains every edge added during the reduction, why matchings correspond to integer flows, how **backward residual arcs** change previously chosen pairings, how to reconstruct the pair list from flow, recognizing perfect matchings, extracting a **minimum vertex cover** from the residual graph via Kőnig's theorem, comparing complexity with specialized algorithms, and handling boundary inputs.

The Java 17+ section is a standalone program: it builds the four-layer network **s → L → R → t**, runs flow augmentation via BFS, prints augmenting paths and the final matching, extracts a minimum vertex cover, and cross-checks against **two independent brute-force solvers** across 5,058 small bipartite graphs and 1,200 seeded inputs. All values are verified against examples and proofs, with no dependencies outside standard Java.

## 1. Definition of Bipartite Matching

Given a bipartite graph G=(L∪R,E). The sets L and R are **disjoint**; every potential pairing edge connects a vertex u in L with a vertex v in R. No valid edge connects two vertices on the same side in this simple model.

A **matching M** is a set of edges such that **no two edges share an endpoint**. If M contains `(u,v)`, both u and v are called **matched**; vertices not appearing in M are **unmatched**.

A **maximum-cardinality matching** is a matching with the **largest number of edges** among all valid matchings. The optimal value is denoted `|M*|`, with the obvious bound:

~~~text
0 <= |M*| <= min(|L|, |R|).
~~~

Student–project model example:

~~~text
L = {A, B}  (two students)
R = {X, Y}  (two projects)

Compatible edges:
A -- X
A -- Y
B -- X
~~~

Picking A–X first and concluding B has no remaining project yields only **one pair**. Yet choosing **A–Y and B–X** achieves **two pairs**, which is optimal. This shows that the greedy algorithm "lock in any valid pair encountered and never revise" is **incorrect** in general.

## 2. Why Reduce Matching to Max Flow?

In the matching model, each L vertex may participate in **at most one matched edge**, and likewise for each R vertex. In network flow, **edge capacities** limit how many units of flow can be sent across an edge.

If every path from source to sink must pass through one left vertex and one right vertex, and the edges "entering the left side", "connecting the two sides", and "leaving the right side" all have capacity 1, then each **unit of integer flow** corresponds to matching one L–R pair.

We add a **super-source s** and a **super-sink t**. The flow network is a **directed** graph even though the original matching graph is usually represented as undirected. Edge direction does not mean a student "flows to" a project in the real world; it simply describes the flow routing used for the reduction.

New goal: maximize flow from s to t. The resulting max flow value must equal the optimal number of pairs; the following sections prove this in both directions.

## 3. Rules for Building the Four-Layer Network

Given L with a vertices and R with b vertices:

1. Add source s and sink t.
2. For **each** u∈L, add directed edge **s→u**, capacity **1**.
3. For **each compatible edge** (u,v)∈E, add directed edge **u→v**, capacity **1**.
4. For **each** v∈R, add directed edge **v→t**, capacity **1**.
5. **Do not add** t→v, v→u, or u→s as **original edges**; necessary reverse directions appear as **backward residual arcs**, managed internally by the max flow algorithm.

Diagram:

~~~text
             compatible        edges
s --(1)--> L --(1 if valid)--> R --(1)--> t

Every simple s->t path in the initial network:
s -> a vertex in L -> a vertex in R -> t.
~~~

**Why use capacity 1 everywhere?** Edge s→u limits u to at most one use; edge v→t limits v to at most one use; edge u→v represents one valid pairing option. Setting capacity 2 on s→u would let one person receive up to two jobs, **no longer standard matching**.

The new network has **N=a+b+2** vertices. The number of physical directed edges before creating residual arcs is **E'=a+|E|+b**. The residual algorithm adds one backward arc for each original edge, so total stored arcs are `2E'`.

## 4. Vertex Indexing When Programming

To avoid mixing up indices of the two sides, the program specifies:

~~~text
source s = 0.

L_i  (i=0..a-1) has network ID = 1+i.

R_j  (j=0..b-1) has network ID = 1+a+j.

sink t = 1+a+b.

Total vertices = a+b+2.
~~~

For a=2, b=2:

~~~text
s = 0
L_0 = 1, L_1 = 2
R_0 = 3, R_1 = 4
t = 5

Compatible edges:
(L_0,R_0), (L_0,R_1), (L_1,R_0)

Network edges:
0->1, 0->2,
1->3, 1->4, 2->3,
3->5, 4->5.

All capacity = 1.
~~~

The numbers `0,1` in a matched pair **are indices within each side**, not global network IDs. For example pair `(0,1)` means **L_0–R_1**, represented in the network by arc **1→4**.

## 5. Forward Direction: A Matching Forms a Flow

Suppose a valid matching M of size k is chosen. For each pair `(u,v)∈M`, send **exactly one unit of flow** along three edges:

~~~text
s -> u -> v -> t.
~~~

Because the matching does not reuse left vertices, no two such paths compete for the same s→u edge. Similarly, no right vertices are reused, so they do not compete for v→t. Each pair uses only one compatible capacity-1 edge u→v. Hence **no edge exceeds capacity**.

At a matched u∈L, one unit enters from s and one unit leaves toward R; at a matched v∈R, one unit enters from L and one unit goes to t. At unmatched vertices, flow is 0. Flow conservation holds at every internal vertex.

Total flow leaving s equals k because there are k pairs. Thus **any k-pair matching induces a valid flow of value k**. Consequently:

~~~text
maximum flow >= maximum matching size.
~~~

This is especially important: the reduction does not discard any valid matching. Every matching has a flow representation.

## 6. Reverse Direction: An Integer Flow Forms a Matching

The reverse direction requires the **integer flow** assumption. The network uses only integer capacities 0 or 1, starts at `f=0`, and augments along residual paths with integer bottlenecks, so Ford–Fulkerson/Edmonds–Karp preserves integer flow; the integrality theorem also guarantees an optimal integer solution exists.

Consider a valid integer flow. For each compatible edge u→v:

- `f(u,v)` can only be 0 or 1 because capacity is 1.
- If `f(u,v)=1`, include pair `(u,v)` in M.
- Capacity-1 edge s→u together with flow conservation at u forces **the total matched edges from u not to exceed 1**.
- Capacity-1 edge v→t together with flow conservation at v forces **the total matched edges into v not to exceed 1**.

Therefore the edges u→v carrying flow 1 **have no conflicting endpoints** and form a matching. The total number of pairs equals the total flow across s→L edges, i.e., **the flow value**.

Thus an integer flow of value F converts into an F-pair matching. Combining with the forward direction:

~~~text
MAXIMUM MATCHING SIZE
         = MAXIMUM FLOW VALUE.
~~~

If an algorithm computes an **arbitrary fractional flow** without guaranteeing integrality, you cannot simply pick all edges with `f>0` as a matching: multiple edges could carry positive fractions through the same vertex. Using **integer capacities and an integer augmenting-flow algorithm** is a critical link.

## 7. Residual Graph Enables Changing Old Pairing Choices

After choosing pair `(u,v)`, original edge u→v has capacity 1 and `f=1`. Residual:

~~~text
Forward arc u->v has residual = 1-f = 0.
Backward arc v->u has residual = f = 1.
~~~

The backward arc v→u allows **revoking the pair u–v** chosen earlier. When an augmenting path traverses that backward arc, flow on the corresponding edge decreases by 1; an old pair is dropped to free a vertex for another pair.

This is precisely the mechanism that finds the optimal matching rather than accepting greedy's mistake. An augmenting path can **alternate between unmatched and matched edges**; after toggling edge states, the pair count increases by 1.

A backward residual arc **is not a new compatibility edge** of the matching problem. For example, given A→X in the network, X→A is a backward arc serving to cancel A–X, not an allowance to match X with A in a new business direction.

## 8. Tracing Two Augmentations on the A,B and X,Y Example

Using indices:

~~~text
s=0, A=L_0=1, B=L_1=2,
X=R_0=3, Y=R_1=4, t=5.

Valid pairs: A-X, A-Y, B-X.
~~~

Run Edmonds–Karp BFS for augmenting paths, with adjacency stored in the program's edge order.

**Pass 1:** finds short path:

~~~text
0 -> 1 -> 3 -> 5
s -> A -> X -> t

Bottleneck = 1.
Current matching: {A-X}.
~~~

Now edge 1→3 is saturated and backward arc 3→1 has residual 1. B is still unmatched and Y is vacant.

**Pass 2:** cannot simply go B→X→t because edge X→t is saturated. However, the residual graph contains path:

~~~text
0 -> 2 -> 3 -> 1 -> 4 -> 5
s -> B -> X -> A -> Y -> t
          ^--- arc X->A is a backward arc
~~~

When augmenting 1 along this path:

- Add B–X.
- Traverse backward arc X→A to **cancel A–X**.
- Add A–Y.
- Both A and B are matched, and both X and Y are matched.

Final matching:

~~~text
M = {(A,Y),(B,X)}
  = {(L_0,R_1),(L_1,R_0)}

|M| = 2.
~~~

The second augmenting path has more arcs than the first, yet **improves the overall matching** by rearranging an earlier pair.

## 9. Why Can Simple Greedy Fail?

A very common approach scans each left vertex and picks the **first available right vertex**, while **not allowing existing pairs to change**. With A before B:

~~~text
A chooses X.
B only has X, which is busy.
Greedy ends with 1 pair.
~~~

Yet a 2-pair matching exists: A–Y, B–X.

Both specialized matching **augmenting-path** algorithms and **max flow with backward residual arcs** fix this by **swapping pairs** along an alternating chain.

That means "already matched" **is not forced to be permanent**. In global optimization, a local pair may need to be undone to increase total pair count.

This does not create two pairs using the same vertex in the process. When pushing flow along the entire residual path, updates coordinate and **preserve capacity constraints**, so the state at the end of every pass remains a valid matching.

## 10. Two Augmentations Correspond to Alternating Paths

In a bipartite graph, a **matching augmenting path** is a path starting at an unmatched left vertex, ending at an unmatched right vertex, with edges alternating:

~~~text
unmatched edge
matched edge
unmatched edge
matched edge
...
unmatched edge.
~~~

Flipping the status of all edges on the path:

- Formerly unmatched edges become matched.
- Formerly matched edges are removed from the matching.
- Total edge count increases by **1** because there is one more unmatched edge than matched edges on the path.

In the flow network, an s-to-t path corresponds to this alternating path after removing s and t; forward L→R arcs represent picking unmatched edges, and backward R→L arcs represent dropping matched edges.

**Berge's lemma:** a matching is maximum by **number of pairs** if and only if **no augmenting path remains**. This is the corresponding phrasing of the no-augmenting-path theorem in max flow. Do not confuse **maximal matching** (cannot directly add a single new edge validly) with **maximum matching** (most pairs): greedy can be maximal without being maximum.

## 11. Running Max Flow via Edmonds–Karp

The Java program uses BFS in the residual graph. In each path search:

1. Initialize queue with s, `seen[s]=true`.
2. From vertex u, inspect only arcs with **residual>0**.
3. For a new vertex v, record **`parentArc[v]`** as the exact arc object u→v.
4. Upon reaching t, backtrack `parentArc` to build the path and find **bottleneck**.
5. Decrease forward arc residual in the traversed direction and increase reverse arc residual; total flow increases by bottleneck.
6. Repeat with **fresh** `seen`/`parentArc` arrays since the residual network changed.
7. When no s→t path can be found, stop. Current flow is maximum.

With a unit-capacity matching network, **every augmentation has bottleneck exactly 1**. Hence the number of passes equals the optimal matching size. This also explains why the Java trace prints **2 paths** when the answer is 2 pairs.

Choosing BFS over DFS does not change the optimal value. BFS guarantees picking a shortest-arc residual augmenting path in each pass, making it **Edmonds–Karp** with general polynomial guarantees.

## 12. Extracting the Matching from Edges Carrying Flow 1

After max flow stops, we do not deduce the matching from the printed augmenting paths, because a later augmenting path can **undo** a pair used earlier. The right way is to check the **final state of each original L→R edge**.

For an original edge with `capacity=1`:

~~~text
f(u,v) = 1 - forwardResidual(u,v).

If forwardResidual(u,v) == 0:
    edge has f=1 => include (u,v) in matching.

If forwardResidual(u,v) == 1:
    edge has f=0 => do not include.
~~~

The program retains the forward `Arc` object of **each input pair** to read residual accurately, then outputs `Pair(left,right)`. Do not use s→L, R→t, or backward residual arcs to build the matching list.

If the input contains duplicate `(u,v)` edges, there will be **two distinct forward `Arc`s**, yet because s→u and v→t both have capacity 1, at most **one** of them can be chosen. The test suite includes a duplicate pair case and confirms the matching has size 1.

## 13. Max-Flow/Min-Cut Theorem Guarantees Optimality

In any directed network, an **s–t cut** partitions vertices into S containing s and T containing t. Cut capacity is the sum of capacities of original edges going from S to T.

Any valid flow has value **at most** the capacity of any cut. When no augmenting path remains in the residual network, S is the set of vertices still **reachable from s along arcs with residual>0**, and t is not in S.

Original edges going S→T are all saturated; edges going T→S carry no forward flow, so:

~~~text
maxFlow = capacity(S,T) = minCut.
~~~

Since we proved optimal matching size equals max flow value, and max flow attains the min-cut upper bound, a matching extracted from max flow is a **globally optimal solution**.

The network built from matching has a special structure; besides obtaining the optimal value, we can also extract a **minimum vertex cover** purely via reachability in the final residual network.

## 14. What Is a Vertex Cover and How Does It Relate to Matching?

A **vertex cover** of a bipartite graph is a vertex set C⊆L∪R such that **every compatible edge (u,v) has at least one endpoint in C**.

Example for graph A–X, A–Y, B–X:

~~~text
{A,B} is a vertex cover (choosing both left vertices).
{X,Y} is also a vertex cover.
{A,X} is also a vertex cover.

There is no 1-vertex cover, because no single vertex
covers all 3 edges simultaneously.
~~~

A matching of k edges **shares no endpoints**, so any vertex cover must contain **at least k vertices** to touch all k edges. Hence:

~~~text
maximum matching size <= minimum vertex cover size.
~~~

For **bipartite graphs**, **Kőnig's theorem** states that these two quantities **are equal**. This is a special property; do not assume it holds for **general non-bipartite graphs**.

## 15. Extracting Minimum Vertex Cover from the Residual Network

After finding max flow, run BFS from s along residual arcs with `residual>0`; call Z the reachable set in the **flow network**. Set:

~~~text
Z_L = Z ∩ L.
Z_R = Z ∩ R.

MinimumVertexCover =
    (L \ Z_L) ∪ Z_R.
~~~

Meaning **pick unreachable left vertices** and **reachable right vertices**.

For the two-left two-right example with a perfect matching, all s→L edges are saturated. No residual edge leaves s, so `Z={s}`; we get:

~~~text
L \ Z_L = {A,B}.
Z_R = ∅.

A minimum vertex cover = {A,B}.
Size = 2 = maximum number of matched pairs.
~~~

A minimum vertex cover **need not be unique**. On the example there are also `{X,Y}` and `{A,X}`, each of two vertices. The reachability formula returns one minimum vertex cover depending on the final matching and residual structure; there is no need to list all solutions.

## 16. Proof of the Reachable Vertex Cover Formula

Set `C=(L\Z_L)∪Z_R` after max flow.

**C is a vertex cover:** suppose a valid edge u∈L, v∈R exists with neither in C. Then u∈Z_L and v∉Z_R. Consider original arc u→v with capacity=1.

- If the forward arc still has `residual=1`, since u is reachable, v is also reachable, contradicting `v∉Z_R`.
- If the forward arc has `residual=0`, edge u–v is matched and backward arc v→u has `residual=1`. Because u is matched, edge s→u is saturated, so s cannot reach u directly. Any residual path to u must enter via the backward arc of matched edge u–v (u has no other incoming edge from the left side in the four-layer structure). That forces v to already be reachable, again a contradiction.

Thus every edge must touch at least one vertex in C.

**C has minimum size:** the reachable cut of the four-layer network has no L→R arc of positive capacity crossing from Z to its complement: any forward arc with positive residual would make the right endpoint reachable; if the arc is matched, the argument above rules out left reachable while right is unreachable.

The capacity of the cut therefore consists only of:

- s→u with `u∈L\Z_L`: each capacity 1.
- v→t with `v∈Z_R`: each capacity 1.

Hence `cutCapacity = |L\Z_L|+|Z_R|=|C|`. By max-flow/min-cut, `|C|` equals the maximum flow value, which equals the maximum matching size. Since every vertex cover has size at least the matching size, C is a **minimum vertex cover**.

This is also a direct proof of **Kőnig's theorem** via network flow.

## 17. Perfect Matching and Hall's Condition

A **left-perfect matching** must match each vertex u∈L exactly once. The check is very simple after finding maximum matching:

~~~text
leftPerfect ⇔ matchingSize == |L|.
~~~

If both sides have the same vertex count and `matchingSize=|L|=|R|`, the matching is a **perfect matching of both sides**. If `|L|≠|R|`, **both sides** cannot be completely matched one-to-one, though the smaller side may still be saturated.

**Hall's theorem:** a matching covering all of L exists if and only if **every subset X⊆L** has at least |X| distinct neighbors in R:

~~~text
|N(X)| >= |X| for all X ⊆ L.
~~~

If two students only fit the same single project, the subset X of those two students has `|N(X)|=1<2`, so both cannot be matched. Hall's theorem explains the failure as **lack of choices**; max flow computes the answer **without enumerating all X**.

**Empty L case:** by mathematical convention, the empty matching covers all of L because no left vertex is left out. If business rules require at least one person assigned, add a separate `|L|>0` check for the application.

## 18. Example with Unmatched Vertices Remaining

Take L with 3 vertices, R with 2 vertices, and edges:

~~~text
L_0 -> R_0.
L_1 -> R_0.
L_2 -> R_1.
~~~

One maximum matching is:

~~~text
M = {(L_0,R_0),(L_2,R_1)}.
|M| = 2.

L_1 is unmatched.
No left-perfect matching exists since |L|=3 while |R|=2.
~~~

After max flow, find Z from s in the residual network. Because L_1 is unmatched, edge s→L_1 retains positive residual; from L_1 we reach R_0, and via the backward arc of matched edge L_0→R_0 we reach L_0. Right vertex R_1 is unreachable.

~~~text
Z_L = {L_0,L_1}.
Z_R = {R_0}.

C = (L \ Z_L) ∪ Z_R
  = {L_2, R_0}.

|C| = 2.
~~~

This is a minimum vertex cover: L_2 touches L_2–R_1, and R_0 touches the remaining two edges. The Java code prints these exact sets to show the formula works even when the matching is not perfect.

## 19. Complexity of the Reduction

Let `a=|L|`, `b=|R|`, `m=|E|` be the number of input compatible pairs (including duplicates if present).

The network has:

~~~text
N = a+b+2 vertices.
E' = a+b+m original directed edges.
2E' arcs in residual adjacency.
~~~

Building the network: O(N+E') time and memory.

The program uses BFS for each path search. On a unit-capacity matching network:

- Each augmentation increases flow by **exactly 1** unit.
- At most `K=min(a,b)` units of flow can travel from s to t.
- Each BFS scans O(N+E') on the residual adjacency list.
- Therefore the time of **this specific implementation** is **O(K(N+E'))**, excluding result logging.
- Base memory for residual network, `parentArc`, `visited`, pair list, and cover is **O(N+E')**.

Because the demo saves **all `augmentingPath` lists** for explanation, it uses an extra **O(KN)** memory in the worst case, since each path can have length O(N). If only the value and final matching are needed, omit the trace field to keep auxiliary memory O(N+E').

The general bound of Edmonds–Karp on arbitrary networks is **O(NE'²)**, independent of capacity values. The tighter **O(K(N+E'))** bound here is sharper and more useful because every capacity is 1 and each augmentation adds 1.

## 20. Comparison with Specialized Matching Algorithms

Network flow is a general reduction that easily accommodates capacity constraints, though it is not always the fastest:

| Method | Focus | Notes |
| --- | --- | --- |
| Max flow via Edmonds–Karp | Build s→L→R→t then BFS on residual | General, easy to prove, suitable for small/medium data |
| Kuhn-style augmenting DFS | Traverse alternating edges in bipartite graph | Typically O(a·m), no real s,t needed |
| Hopcroft–Karp | Find multiple shortest augmenting paths in one phase | O(m√(a+b)) for simple bipartite matching |
| Min-cost max-flow | Costs/profits on each pair | Solves weighted matching with matching objective |
| Hungarian algorithm | Assignment problem with cost matrix | Specialized for weighted assignment, typically O(n³) |
| Flow with vertex capacities >1 | One vertex allowed multiple partners | Form of b-matching or capacitated allocation, no longer 1–1 |

For large bipartite graphs with many edges, **Hopcroft–Karp** usually outperforms textbook Edmonds–Karp by processing multiple augmenting paths per phase. However, the max flow reduction becomes invaluable when problems add capacity, group, quota, or network constraints.

**Warning on weights:** if pairs have differing values/costs, maximizing pair count is not enough. You cannot simply change capacities from 1 to scores and hope max flow optimizes total score; a **minimum-cost flow** or proper assignment algorithm is needed.

## 21. Multiedges, Isolated Vertices, Empty Sides, and Invalid Input

**Duplicate compatibility edges:** two identical `(u,v)` records may appear in the data. If only asking whether pairing is possible, deduplicating before building works; the Java demo **allows duplicates** and creates two separate residual edges, yet the matching still never uses u or v twice thanks to capacity-1 s→L and R→t edges.

**Isolated vertices:** a student connected to no project cannot match. Matching size is still computed for remaining vertices; isolated vertices can appear in the reachable set after max flow without creating new pairs.

**One side empty:** no path crosses the four layers s→L→R→t, so the answer is 0 and the matching is empty. Minimum vertex cover is also empty because no L–R edges need covering.

**Different partition sizes:** `matchingSize≤min(a,b)`; you cannot conclude everyone was assigned solely from `matchingSize=b` when `a>b`.

**Wrong-side or out-of-range endpoints:** `Pair(left,right)` data must have `left` in `[0,a)` and `right` in `[0,b)`. Negative numbers, nulls, or out-of-range indices are rejected; the code explicitly throws `IllegalArgumentException`.

**Non-bipartite graphs:** you cannot take an edge between two vertices in the same group and force it into an L→R model while preserving the problem. First ensure two disjoint groups with every valid edge crossing sides, or use a general-graph matching algorithm.

**Demo limit:** total `a+b` at most 1000; this limit gives the documentation a clear contract for practical testing, not a theoretical limit of the method.

## 22. Complete Java 17+: Flow Network, Matching, and Vertex Cover

Save all code below in **`BipartiteMatchingAsFlow.java`**. The program performs:

1. **`solve(a,b,edges)`:** validates input, builds s→L→R→t network with all capacities 1.
2. **`ResidualNetwork.addEdge`:** creates forward/backward `Arc` pairs and links reverse pointers.
3. **`findPath`:** BFS over arcs with positive residual; returns `parent` arc array to reconstruct the augmenting path.
4. **Update residual:** decreases forward residual along the path, increases backward residual to allow re-pairing.
5. **Extract matching:** checks forward L→R arcs with residual 0; ensures no shared endpoints.
6. **Extract minimum vertex cover:** BFS reachable from s after max flow; returns `L\Z_L` and `Z_R`.
7. **Independent oracles:** uses backtracking to enumerate matchings and bitmasking to enumerate vertex covers on small inputs.
8. **Testing:** exhaustive small graphs, random inputs with duplicate edges, a 100×100 perfect matching instance, and invalid-input cases.

**Input:** `leftSize,rightSize≥0`; `leftSize+rightSize≤1000`; non-null `Pair` list; each pair valid in 0-based bounds of each side; duplicate pairs allowed. Result holds optimal pair count, chosen pairs, cover indices for both sides, and augmenting paths in **network IDs**. Result lists are defensively copied; each augmenting path is also copied into an immutable list.

This run intentionally keeps traces for easier learning. If applied to large networks, remove the trace to save memory; do not confuse historical augmenting-path lists with the **final matching**, since a later augmenting path can undo an earlier pair.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

public final class BipartiteMatchingAsFlow {
    public record Pair(int left, int right) {
        @Override public String toString() {
            return "(" + left + "," + right + ")";
        }
    }

    public record Result(int cardinality, List<Pair> pairs,
                         List<Integer> leftCover, List<Integer> rightCover,
                         List<List<Integer>> augmentingPaths) {
        public Result {
            pairs = List.copyOf(pairs);
            leftCover = List.copyOf(leftCover);
            rightCover = List.copyOf(rightCover);
            List<List<Integer>> paths = new ArrayList<>();
            for (List<Integer> p : augmentingPaths) {
                paths.add(List.copyOf(p));
            }
            augmentingPaths = List.copyOf(paths);
        }
    }

    private static final class Arc {
        final int from;
        final int to;
        int residual;
        Arc reverse;
        Arc(int from, int to, int residual) {
            this.from = from;
            this.to = to;
            this.residual = residual;
        }
    }

    private static final class ResidualNetwork {
        final List<List<Arc>> adj;

        ResidualNetwork(int n) {
            adj = new ArrayList<>(n);
            for (int i = 0; i < n; i++) {
                adj.add(new ArrayList<>());
            }
        }

        Arc addEdge(int u, int v, int cap) {
            Arc forward = new Arc(u, v, cap);
            Arc backward = new Arc(v, u, 0);
            forward.reverse = backward;
            backward.reverse = forward;
            adj.get(u).add(forward);
            adj.get(v).add(backward);
            return forward;
        }

        Arc[] findPath(int source, int sink) {
            Arc[] parent = new Arc[adj.size()];
            boolean[] seen = new boolean[adj.size()];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[source] = true;
            queue.add(source);
            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (Arc arc : adj.get(u)) {
                    if (arc.residual == 0 || seen[arc.to]) {
                        continue;
                    }
                    seen[arc.to] = true;
                    parent[arc.to] = arc;
                    if (arc.to == sink) {
                        return parent;
                    }
                    queue.add(arc.to);
                }
            }
            return null;
        }

        boolean[] reachable(int source) {
            boolean[] seen = new boolean[adj.size()];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[source] = true;
            queue.add(source);
            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (Arc arc : adj.get(u)) {
                    if (arc.residual > 0 && !seen[arc.to]) {
                        seen[arc.to] = true;
                        queue.add(arc.to);
                    }
                }
            }
            return seen;
        }
    }

    private BipartiteMatchingAsFlow() { }

    public static Result solve(int leftSize, int rightSize,
                               List<Pair> edges) {
        if (leftSize < 0 || rightSize < 0 ||
                (long) leftSize + rightSize > 1000 || edges == null) {
            throw new IllegalArgumentException("invalid bipartite input");
        }
        for (Pair edge : edges) {
            if (edge == null ||
                    edge.left() < 0 || edge.left() >= leftSize ||
                    edge.right() < 0 || edge.right() >= rightSize) {
                throw new IllegalArgumentException("invalid pair");
            }
        }

        int source = 0;
        int sink = leftSize + rightSize + 1;
        ResidualNetwork net = new ResidualNetwork(sink + 1);
        for (int i = 0; i < leftSize; i++) {
            net.addEdge(source, 1 + i, 1);
        }

        List<Arc> pairArcs = new ArrayList<>();
        for (Pair e : edges) {
            pairArcs.add(net.addEdge(1 + e.left(),
                    1 + leftSize + e.right(), 1));
        }
        for (int j = 0; j < rightSize; j++) {
            net.addEdge(1 + leftSize + j, sink, 1);
        }

        int total = 0;
        List<List<Integer>> paths = new ArrayList<>();
        while (true) {
            Arc[] parent = net.findPath(source, sink);
            if (parent == null) {
                break;
            }
            int delta = Integer.MAX_VALUE;
            List<Integer> path = new ArrayList<>();
            int v = sink;
            path.add(v);
            while (v != source) {
                Arc arc = parent[v];
                if (arc == null) {
                    throw new AssertionError("broken BFS path");
                }
                delta = Math.min(delta, arc.residual);
                v = arc.from;
                path.add(v);
            }
            java.util.Collections.reverse(path);
            if (delta != 1) {
                throw new AssertionError("unit network must augment by one");
            }
            for (int to = sink; to != source; ) {
                Arc arc = parent[to];
                arc.residual -= delta;
                arc.reverse.residual += delta;
                to = arc.from;
            }
            total += delta;
            paths.add(path);
        }

        List<Pair> matching = new ArrayList<>();
        boolean[] usedLeft = new boolean[leftSize];
        boolean[] usedRight = new boolean[rightSize];
        for (int i = 0; i < edges.size(); i++) {
            if (pairArcs.get(i).residual == 0) {
                Pair p = edges.get(i);
                if (usedLeft[p.left()] || usedRight[p.right()]) {
                    throw new AssertionError("matching uses vertex twice");
                }
                usedLeft[p.left()] = true;
                usedRight[p.right()] = true;
                matching.add(p);
            }
        }

        boolean[] seen = net.reachable(source);
        List<Integer> coverLeft = new ArrayList<>();
        List<Integer> coverRight = new ArrayList<>();
        for (int i = 0; i < leftSize; i++) {
            if (!seen[1 + i]) {
                coverLeft.add(i);
            }
        }
        for (int j = 0; j < rightSize; j++) {
            if (seen[1 + leftSize + j]) {
                coverRight.add(j);
            }
        }
        if (total != matching.size() ||
                total != coverLeft.size() + coverRight.size()) {
            throw new AssertionError("flow/matching/cover mismatch");
        }
        return new Result(total, matching, coverLeft, coverRight, paths);
    }

    private static int bruteMatching(boolean[][] allowed, int i,
                                     int usedMask, int rightSize) {
        if (i == allowed.length) {
            return 0;
        }
        int best = bruteMatching(allowed, i + 1, usedMask, rightSize);
        for (int j = 0; j < rightSize; j++) {
            if (allowed[i][j] && (usedMask & (1 << j)) == 0) {
                best = Math.max(best, 1 + bruteMatching(
                        allowed, i + 1, usedMask | (1 << j), rightSize));
            }
        }
        return best;
    }

    private static int bruteCover(int leftSize, int rightSize,
                                  List<Pair> edges) {
        int best = leftSize + rightSize;
        int total = 1 << (leftSize + rightSize);
        for (int mask = 0; mask < total; mask++) {
            if (Integer.bitCount(mask) >= best) {
                continue;
            }
            boolean coversAll = true;
            for (Pair p : edges) {
                if ((mask & (1 << p.left())) == 0 &&
                        (mask & (1 << (leftSize + p.right()))) == 0) {
                    coversAll = false;
                    break;
                }
            }
            if (coversAll) {
                best = Integer.bitCount(mask);
            }
        }
        return best;
    }

    private static void verifyOne(int leftSize, int rightSize,
                                  List<Pair> edges) {
        Result answer = solve(leftSize, rightSize, edges);
        boolean[][] allowed = new boolean[leftSize][rightSize];
        for (Pair p : edges) {
            allowed[p.left()][p.right()] = true;
        }

        int matchingOracle = bruteMatching(allowed, 0, 0, rightSize);
        int coverOracle = bruteCover(leftSize, rightSize, edges);
        if (matchingOracle != answer.cardinality() ||
                coverOracle != answer.cardinality()) {
            throw new AssertionError("brute matching/cover mismatch");
        }

        boolean[] usedL = new boolean[leftSize], usedR = new boolean[rightSize];
        for (Pair p : answer.pairs()) {
            if (!allowed[p.left()][p.right()] ||
                    usedL[p.left()] || usedR[p.right()]) {
                throw new AssertionError("invalid matching witness");
            }
            usedL[p.left()] = true;
            usedR[p.right()] = true;
        }
        if (answer.pairs().size() != answer.cardinality() ||
                answer.augmentingPaths().size() != answer.cardinality()) {
            throw new AssertionError("incorrect flow trace size");
        }

        boolean[] inCoverL = new boolean[leftSize];
        boolean[] inCoverR = new boolean[rightSize];
        for (int i : answer.leftCover()) {
            if (inCoverL[i]) {
                throw new AssertionError("duplicate left cover vertex");
            }
            inCoverL[i] = true;
        }
        for (int j : answer.rightCover()) {
            if (inCoverR[j]) {
                throw new AssertionError("duplicate right cover vertex");
            }
            inCoverR[j] = true;
        }
        for (Pair p : edges) {
            if (!inCoverL[p.left()] && !inCoverR[p.right()]) {
                throw new AssertionError("uncovered edge");
            }
        }
        for (List<Integer> path : answer.augmentingPaths()) {
            if (path.size() < 4 ||
                    path.get(0) != 0 ||
                    path.get(path.size() - 1) != leftSize + rightSize + 1) {
                throw new AssertionError("bad augmenting path endpoints");
            }
            boolean[] seen = new boolean[leftSize + rightSize + 2];
            for (int v : path) {
                if (v < 0 || v >= seen.length || seen[v]) {
                    throw new AssertionError("bad augmenting path vertex");
                }
                seen[v] = true;
            }
        }
    }

    private static void expectInvalid(Runnable call) {
        try {
            call.run();
        } catch (IllegalArgumentException correct) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void verify() {
        int exhaustive = 0;
        for (int left = 0; left <= 4; left++) {
            for (int right = 0; right <= 3; right++) {
                int bits = left * right;
                for (int mask = 0; mask < (1 << bits); mask++) {
                    List<Pair> edges = new ArrayList<>();
                    for (int i = 0; i < left; i++) {
                        for (int j = 0; j < right; j++) {
                            if ((mask & (1 << (i * right + j))) != 0) {
                                edges.add(new Pair(i, j));
                            }
                        }
                    }
                    verifyOne(left, right, edges);
                    exhaustive++;
                }
            }
        }

        Random rng = new Random(3462026L);
        int seeded = 0;
        for (int left = 1; left <= 6; left++) {
            for (int trial = 0; trial < 200; trial++) {
                int right = rng.nextInt(6);
                int m = rng.nextInt(left * right + 6);
                List<Pair> edges = new ArrayList<>();
                for (int e = 0; e < m; e++) {
                    if (right > 0) {
                        edges.add(new Pair(
                                rng.nextInt(left), rng.nextInt(right)));
                    }
                }
                verifyOne(left, right, edges);
                seeded++;
            }
        }

        List<Pair> diagonal = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            diagonal.add(new Pair(i, i));
            diagonal.add(new Pair(i, (i + 1) % 100));
        }
        if (solve(100, 100, diagonal).cardinality() != 100) {
            throw new AssertionError("larger perfect matching failed");
        }

        expectInvalid(() -> solve(-1, 1, List.of()));
        expectInvalid(() -> solve(1, -1, List.of()));
        expectInvalid(() -> solve(1001, 0, List.of()));
        expectInvalid(() -> solve(1, 1, null));
        expectInvalid(() -> solve(1, 1, List.of(new Pair(1, 0))));
        expectInvalid(() -> solve(1, 1, List.of(new Pair(0, -1))));
        expectInvalid(() -> solve(1, 1, Arrays.asList((Pair) null)));

        System.out.println("Exhaustive bipartite graphs: " + exhaustive + " PASS");
        System.out.println("Seeded multigraph inputs: " + seeded + " PASS");
        System.out.println("Perfect size-100 instance: PASS");
        System.out.println("Invalid-input checks: PASS");
    }

    public static void main(String[] args) {
        Result example = solve(2, 2, List.of(
                new Pair(0, 0), new Pair(0, 1), new Pair(1, 0)));
        System.out.println("Maximum matching size: " + example.cardinality());
        System.out.println("Matched pairs: " + example.pairs());
        System.out.println("Augmenting path 1: " + example.augmentingPaths().get(0));
        System.out.println("Augmenting path 2: " + example.augmentingPaths().get(1));
        System.out.println("Minimum cover L: " + example.leftCover());
        System.out.println("Minimum cover R: " + example.rightCover());
        System.out.println("Left-perfect: " + (example.cardinality() == 2));

        Result partial = solve(3, 2, List.of(
                new Pair(0, 0), new Pair(1, 0), new Pair(2, 1)));
        System.out.println("Partial matching: " + partial.pairs());
        System.out.println("Partial cover L/R: " +
                partial.leftCover() + " / " + partial.rightCover());
        System.out.println("Both-partitions-perfect: " +
                (partial.cardinality() == 3 && partial.cardinality() == 2));

        System.out.println("No edges: " + solve(2, 3, List.of()).cardinality());
        System.out.println("Empty left: " + solve(0, 3, List.of()).cardinality());
        System.out.println("Parallel duplicates: " + solve(1, 1,
                List.of(new Pair(0, 0), new Pair(0, 0))).cardinality());
        verify();
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac BipartiteMatchingAsFlow.java
java BipartiteMatchingAsFlow
~~~

**Exact stdout** of the program when run successfully:

~~~text
Maximum matching size: 2
Matched pairs: [(0,1), (1,0)]
Augmenting path 1: [0, 1, 3, 5]
Augmenting path 2: [0, 2, 3, 1, 4, 5]
Minimum cover L: [0, 1]
Minimum cover R: []
Left-perfect: true
Partial matching: [(0,0), (2,1)]
Partial cover L/R: [2] / [0]
Both-partitions-perfect: false
No edges: 0
Empty left: 0
Parallel duplicates: 1
Exhaustive bipartite graphs: 5058 PASS
Seeded multigraph inputs: 1200 PASS
Perfect size-100 instance: PASS
Invalid-input checks: PASS
~~~

In the first part, the first flow carries pair L_0–R_0; the second augmenting path traverses backward residual arc R_0→L_0, swaps the old pair to L_0–R_1, and matches L_1–R_0. The final two pairs correspond to two L→R edges carrying flow 1; the indices 0–5 printed in the augmenting paths are **network indices**, not per-side indices.

## 23. Independent Oracle: Brute-Forcing All Small Matchings

To avoid comparing max flow only against another max flow implementation that might share a residual bug, the code includes **`bruteMatching`**, operating directly on the boolean permission matrix `allowed[i][j]`.

Backtracking procedure:

~~~text
best(i, usedRight):
    If i == a: return 0.

    Option 1: skip L_i:
        answer = best(i+1, usedRight)

    Option 2: for each R_j adjacent to L_i,
                  and R_j not yet used:
        answer = max(answer,
                     1 + best(i+1, usedRight with j added))

    Return answer.
~~~

For each left vertex, the oracle either leaves it unmatched or matches it with **one** unused right vertex. It does not rely on source, sink, residual, or BFS, so its logic is independent of the flow implementation.

Backtracking complexity can grow exponentially or factorially with graph size, so use it only for small inputs. In real runs with large n, **do not** use brute force as the main algorithm; it is a reliable testing tool.

Duplicate input pairs collapse into a boolean entry in the `allowed` matrix, faithfully reflecting compatibility graphs: the same `(u,v)` appearing twice does not create a chance to match more people.

## 24. Independent Oracle: Brute-Forcing Vertex Cover

In addition to brute-force matching, the code computes **minimum vertex cover** without using the reachable formula.

With `a+b` vertices, an `(a+b)`-bit bitmask represents an arbitrary subset C. That subset is a valid cover when for **every edge `(u,v)`**, at least one of the two bits corresponding to u or v is set.

Pseudocode:

~~~text
minCover = a+b

for mask from 0 to 2^(a+b)-1:
    if popcount(mask) >= minCover:
        skip because no improvement possible

    check every edge (u,v):
        left u selected? or right v selected?

    if every edge is covered:
        minCover = popcount(mask)

return minCover
~~~

This enumerates **vertex subsets**, completely distinct from `bruteMatching` which enumerates **left-side pairing choices**. These two independent oracles also verify Kőnig's theorem across the test domain: when the algorithm and both oracles return the same value, flow, matching, and cover are checked simultaneously.

Do not use the vertex-cover oracle for large `a+b`, because it takes `O(2^(a+b)·m)` in the worst case.

## 25. Exhaustive Testing Over 5,058 Bipartite Graphs

The program generates **all simple labeled bipartite graphs** with a from 0 to 4 and b from 0 to 3. Each pair `(i,j)` has a choice of present or absent; the number of graphs for fixed a, b is `2^(a·b)`.

Total cases:

~~~text
a=0, b=0..3:  1+1+1+1            =    4.
a=1, b=0..3:  1+2+4+8            =   15.
a=2, b=0..3:  1+4+16+64          =   85.
a=3, b=0..3:  1+8+64+512         =  585.
a=4, b=0..3:  1+16+256+4096      = 4369.

Total = 4+15+85+585+4369 = 5058 graphs.
~~~

For each graph, `verifyOne` verifies:

- Cardinality equals `bruteMatching`.
- Cardinality equals `minCover` from the bitmask oracle.
- Returned pairs are real edges and use no left/right vertex twice.
- Every augmenting path starts at s, ends at t, and repeats no vertex.
- Each augmentation pushes one unit in the unit-capacity network, so path count equals cardinality.
- Extracted cover vertices contain no duplicates, and the cover touches **every input edge**.

Exhaustive testing covers empty graphs, isolated vertices, single edges, partner contention, perfect matchings, non-perfect matchings, and graphs with multiple optimal matchings. The goal is not to demand one fixed unique matching, but to check that every returned matching is **valid and attains optimal pair count**.

## 26. Testing 1,200 Inputs with Duplicate Pairs and Edge Cases

The code uses `Random(3462026L)` for a from 1 to 6, generating 200 inputs per a, totaling **6×200=1,200 test cases**. The right vertex count b is picked randomly from 0 to 5. Pair lists are created by sampling left/right indices independently, allowing **duplicate pairs**, isolated vertices, or unbalanced sides.

Each input is checked against `bruteMatching` and `bruteCover`, plus the matching/cover checks as in exhaustive testing. Allowing duplicate pairs is an important check: even with two `(u,v)` records, optimal selection still forbids using the same u or v twice.

Other tests:

- **100 left and 100 right:** includes diagonal pairs `(i,i)`, so a perfect matching of size 100 exists. The code also adds `(i,(i+1) mod 100)` to test when multiple choices exist.
- **Empty partitions or no edges:** matching size 0; cover empty.
- **One pair appearing twice:** matching size 1, not 2.
- **Invalid inputs:** negative sizes, exceeding the demo limit, null list, null pair, and out-of-range indices must be rejected.

In total there are **5,058+1,200=6,258 graphs/inputs** across the two large suites, plus edge cases. The PASS lines printed to stdout were executed; they verify the implementation, yet **do not replace the proof** via flow integrality and the max-flow/min-cut theorem.

## 27. Common Mistakes When Reducing Matching to Flow

1. **Not separating L and R** when indexing, causing wrong-side edges or ID collisions.
2. **Setting capacity s→L greater than 1**, accidentally allowing one person multiple jobs.
3. **Setting capacity R→t greater than 1**, allowing one job multiple people in standard matching.
4. **Forgetting L→R edges for a valid pair**, undercounting the answer.
5. **Adding L→R edges for incompatible pairs**, artificially inflating the answer.
6. **Adding both directions as original edges** thinking matching is undirected; this alters the network structure and results.
7. **Omitting backward residual arcs**, preventing revision of already chosen pairings.
8. **Treating backward residual arcs as real matched pairs**, corrupting the matching list.
9. **Taking pairs from historical augmenting paths as the final result**, forgetting later paths can cancel earlier pairs.
10. **Collecting all edges with residual=0** including s→L and R→t; only original L→R edges should be checked.
11. **Failing to store forward `Arc` references** when duplicate edges exist, misreading backward arcs or zero-flow duplicates.
12. **Not resetting `seen`/`parentArc` on each BFS**, missing new augmenting paths after residual updates.
13. **Confusing maximal with maximum matching**, accepting greedy without checking alternating paths.
14. **Treating maximum cardinality as max total weight**, even when pairs carry differing weights.
15. **Omitting the integer-flow requirement**, then extracting a matching from fractional flows.
16. **Confusing vertex cover with edge cover** — two distinct concepts.
17. **Applying the reachable cover formula before max flow completes**, with no minimality guarantee.
18. **Swapping L/R roles in the cover formula**, which must be unreachable L plus reachable R.
19. **Assuming a matching is perfect just because pair count equals |R|**, when `|L|>|R|` leaves unmatched left vertices.
20. **Using plain max flow for weighted assignment**, lacking a cost-optimization mechanism.
21. **Running the bitmask cover oracle on large inputs**, when the oracle is only for small tests.
22. **Storing all augmenting paths unnecessarily**, inflating memory to O(KN).
23. **Failing to check empty L/R or zero-edge inputs**, causing index errors when the valid answer is 0.
24. **Not clarifying whether duplicate pairs represent one relation or multiple physical capacities**, causing mismatches between business rules and code.

## 28. Procedure for Solving a Matching Problem via Flow

1. Read the problem and identify the **two disjoint groups** L, R and **compatibility edges** between them.
2. Distinguish the **maximum pair count** goal from variants with costs, quotas, or priorities.
3. Fix per-side indexing conventions in L/R and global network vertex indexing.
4. Build source s, sink t, and edges **s→L capacity 1**, **L→R capacity 1**, **R→t capacity 1**.
5. Create forward/backward residual arcs with paired reverse pointers.
6. Run max flow until **no augmenting path remains** in the residual network.
7. Extract the matching from **original L→R edges with flow=1**; verify no vertex is used twice.
8. Matching size equals max flow; check the `min(|L|,|R|)` bound.
9. If all of L must be covered, check `matchingSize==|L|`; if globally perfect is required, also require `|L|=|R|`.
10. If a **minimum vertex cover** is needed, run BFS from s in the final residual network and take `(L\Z_L)∪Z_R`.
11. If the problem involves weights/quotas, consider min-cost max-flow or a suitably capacitated variant, not arbitrary hacks.
12. Test at least: greedy fails, isolated vertices, duplicate edges, empty partitions, perfect matching, and non-perfect matching.
13. Cross-check small inputs against brute-force matching/cover before scaling up.

## 29. Practice Exercises

**Exercise 1 — Network construction:** given L={A,B}, R={X,Y}, E={A–X,A–Y,B–X}, assign IDs s,L,R,t as in section 4, and list all original edges and capacities. Count N and E' exactly.

**Exercise 2 — Tracing two augmentations by hand:** start at `f=0`. Trace path 0→1→3→5 and update every arc's residual. Then find path 0→2→3→1→4→5 and identify which matched edge gets canceled.

**Exercise 3 — Greedy counterexample:** pick A–X then try matching B. Why does greedy without re-pairing return 1 while augmenting paths return 2? Distinguish maximal and maximum.

**Exercise 4 — Reduction proof:** from a k-pair matching build a flow of value k. From an integer flow F extract an F-pair matching. State the exact role of all three types of unit-capacity edges.

**Exercise 5 — Vertex cover:** using the example's residual network, find reachable Z and compute `C=(L\Z_L)∪Z_R`. Verify C covers every bipartite edge and `|C|=|M*|=2`.

**Exercise 6 — Imperfect matching:** given L with 3 vertices, R with 2 vertices, and edges `(0,0),(1,0),(2,1)`, find a maximum matching, which side keeps an unmatched vertex, and a minimum vertex cover. Use Hall's theorem to explain why all of L cannot be covered.

**Exercise 7 — Duplicate edges:** add two identical records `(L_0,R_0)`. Build two separate residual arc pairs; prove at most one pair can still be matched thanks to capacity-1 s→L_0 and R_0→t edges.

**Exercise 8 — Counting total cases:** for `a≤4,b≤3`, compute `∑2^(a·b)=5,058` by hand. Pick a few random cases and compare code output against `bruteMatching`.

**Exercise 9 — Extending capacity:** one advisor can supervise up to 3 students, and each student gets one advisor. Change **s→advisor** capacity to 3; advisor→student and student→t remain 1. Explain why this is **capacitated allocation**, no longer 1–1 matching.

**Exercise 10 — Costed assignment:** each person–job pair has a distinct cost, and the problem asks to maximize pair count then minimize total cost. Sketch how to use **min-cost max-flow** with capacity 1 and cost on L→R edges; explain why plain max flow does not guarantee cost optimality.

**Exercise 11 — Performance optimization:** for large `a+b`, try Hopcroft–Karp instead of Edmonds–Karp, cross-checking pair counts and validity on small cases. Do not compare only the matching list because multiple optimal answers may exist.

**Exercise 12 — Omitting traces:** modify the program to return only `maxMatching`, selected pairs, and minimum cover. Compare memory usage against storing all augmenting paths when K is very large.

**Conclusion:** the **maximum-cardinality bipartite matching** problem reduces exactly to **max flow** using a four-layer network s→L→R→t with all capacities equal to 1. Every matching creates an integer flow of equal value, and every integer flow yields a valid matching back; thus the two problems share the same optimal value. **Backward residual arcs** allow revoking and swapping old pairs to surpass greedy, while having no augmenting path guarantees optimality. From the final residual network, **`(L\Z_L)∪Z_R`** extracts a minimum vertex cover and illustrates Kőnig's theorem. This is a pivotal reduction for generalizing from one-to-one matching to problems with quotas, priorities, and costs.
