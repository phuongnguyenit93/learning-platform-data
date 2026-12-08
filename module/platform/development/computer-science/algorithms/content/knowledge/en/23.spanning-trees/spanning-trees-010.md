# Edge Swapping for Second-Best Spanning Trees and Handling Equal Weights

> **Topic:** Computer Science Algorithms → Spanning Trees.  
> **Goal:** Find another spanning tree from an existing MST by **adding one edge and removing one edge on the cycle**, distinguish **another MST with the same sum** from a **spanning tree with total weight strictly greater than the MST**; handle equal weights, negative weights, parallel edges, self-loops, and disconnected components; progress from simple tree-path scans to **LCA + top two distinct maximum weights**, implement in Java 17, and verify via brute force.

## 1. Two Distinct Meanings of "Second Spanning Tree"

Given a **weighted undirected** graph `G=(V,E)` where each edge has a **unique ID**, assume `G` has at least one vertex and is **connected**. A **spanning tree** `T` contains all vertices, has no cycles, and has `n−1` edges. A **minimum spanning tree (MST)** minimizes total edge weight:

`W = Σ_(e∈T) w(e)`.

Once an MST `T` is known, distinguish:

- **Minimum different spanning tree**: find `T'` with a **different edge-ID set from `T`** minimizing total weight. **The total may equal `W`**, because multiple MSTs can tie for optimal.
- **Strictly second-best MST** (*second distinct cost*): find `T'` with `weight(T')>W` and minimum total weight. If every spanning tree weighs `W`, **no strict answer exists**.
- **Another MST:** find `T'` different from `T` **with** `weight(T')=W`. If one exists, the MST is not unique.

If a problem merely says "second MST" without specifying whether **equal weight** is allowed, read the statement and sample cases carefully. The two variants have **different answers** on graphs with equal-weight edges.

### 1.1. Multiple Trees Yet No Strictly Larger Weight

A triangle whose three edges all weigh 1. Every spanning tree picks two edges, always summing to 2. There are **3 distinct MSTs** by edge set, yet **no** spanning tree with sum `>2`.

Conversely, triangle `1,1,2` has **only one MST** using the two 1s (total 2); both the lightest different tree and the strict second-best tree sum to 3.

### 1.2. Parallel Edges

Two edges `(0,1)` both weighing 5 yet having **two distinct IDs** are separate choices in a multigraph. If one is chosen in the tree, swapping it for the other yields a tree with a **different edge set** and unchanged sum.

If a problem treats parallel edges sharing endpoints as indistinguishable or restricts to simple graphs, align solution-counting semantics before concluding the MST is unique.

## 2. Graph Connectivity Condition and MSF

A spanning tree over **all of `G`** exists if and only if undirected `G` is **connected** (for `n>=1`). If `G` has `k>1` connected components, **no graph-wide MST exists**.

Kruskal then produces a **minimum spanning forest (MSF)**: one MST per **original component**, totaling `n−k` edges. Isolated vertices form single-vertex edgeless trees.

Edge-swap formulas can still be applied **inside each tree of the MSF** to find another MSF or a forest with weight strictly above the minimum, provided **full connectivity inside each original component is preserved**. Never connect separate components using nonexistent edges.

Example `n=5`: component `{0,1,2}` has `0—1:1, 1—2:2, 0—2:2`; component `{3,4}` has **two parallel edges** of weight 5. The MSF sums to `1+2+5=8`, with multiple MSFs of 8; the next larger total is **9**. Still, we **cannot** call them MSTs spanning all 5 vertices.

For `n=1`, a single edgeless vertex has a unique spanning tree of total 0 and no different tree. For `n=0`, this lesson adopts the convention of an empty forest with total 0 and 0 components, without calling it an MST.

## 3. The Add-One-Edge, Remove-One-Edge Swap

Suppose `T` is an undirected spanning tree. Between any two vertices `u` and `v` there is a **unique simple path** in `T`, denoted `P_T(u,v)`.

Pick an edge `e=(u,v)` **outside `T`** with `u!=v`. Adding `e` to `T` creates **exactly one cycle** consisting of `e` and path `P`.

Removing **any edge `f` belonging to `P`** yields a new spanning tree:

`T' = T + e − f`.

The vertex set is unchanged, the edge count stays `n−1`, the cycle is broken, and connectivity is preserved.

New tree total:

`weight(T') = W + w(e) − w(f)`.

**Never delete an edge outside `P`:** the cycle created by `e` would remain while another part of the tree disconnects. Deleting `e` back simply returns the original tree `T`, producing no new solution.

### 3.1. Self-Loops Do Not Participate in Swaps

For `e=(u,u)`, the "path" from `u` to itself has zero edges, and adding `e` forms a 1-edge cycle. There is no old path edge to remove while keeping `e` valid. Hence **skip self-loops** even with very negative weights.

### 3.2. Parallel Edges Are Valid Swaps If Distinct in ID

If non-tree edge `e` is parallel to `f∈T`, path `P` between `e`'s endpoints may consist solely of `f`. Swapping `+e−f` is valid. If `w(e)==w(f)`, this creates **another MST**; if `w(e)>w(f)`, it creates a heavier tree.

## 4. Checking MST via Maximum Path Weight

Define:

`M(e) = max { w(f) : f ∈ P_T(u,v) }`

for non-tree edge `e=(u,v), u≠v`.

If `T` is an MST, for **every** non-tree edge:

`w(e) >= M(e)`.

**Proof:** if `w(e)<M(e)`, dropping an edge `f` on `P` with `w(f)=M(e)` and adding `e` reduces the total:

`W' = W + w(e) − M(e) < W`.

This contradicts `T` being an MST.

Conversely, if a spanning tree `T` satisfies `w(e)>=M(e)` for every non-loop edge `e` outside `T`, it is an MST. This follows from the **cycle property and exchange argument**: if a lighter tree existed, an edge swap would strictly decrease `T`'s sum.

### 4.1. When Is an MST Not Unique?

An MST `T` is **not unique if and only if** there exists a non-tree edge with:

`w(e) = M(e)`.

Removing a path edge of weight `M(e)` and adding `e` keeps total `W` while changing the edge set.

If every non-tree edge satisfies `w(e)>M(e)`, every swap strictly increases the sum; the MST is **unique**.

**Never** glance at an edge table, see two equal weights, and conclude two MSTs exist. Equal weights must actually permit a valid equal-cost cycle swap.

### 4.2. Bridges and Mandatory Edges

If edge `f` of `G` is a **bridge** (deleting `f` increases component count), every spanning tree must contain `f`. No non-tree edge creates a cycle containing `f` to replace it. This holds even if `f` is very heavy.

### 4.3. Negative Weights Cause No Trouble

MST/Kruskal/Prim **do not require non-negative weights** like Dijkstra. The equation `W+w(e)−w(f)` and path comparisons hold for negative, zero, and positive weights. Just **never use `0` as a "no max yet" sentinel** on all-negative paths.

## 5. Problem A: Minimum Different Spanning Tree

For a fixed non-tree edge `e`, to minimize:

`W + w(e) − w(f)`

over `f` in `P`, we must remove the path edge with the **largest** weight:

`f_max(e) = argmax_(f∈P) w(f)`.

Thus the cost of the lightest different tree via `e` is:

`C_different(e) = W + w(e) − M(e)`.

Scan **all valid non-loop edges outside `T`** and take the minimum `C`.

- If any candidate equals `W` ⇒ another MST with the same sum exists.
- If all candidates `>W` ⇒ `T` is the unique MST; the smallest candidate is also the strict second-best tree.
- If no valid non-tree edges exist ⇒ no different tree exists (e.g., the graph itself is already a tree).

When multiple edges on the path tie for max, any of them can be dropped. For deterministic witness output, pick the **smallest edge ID** among tied max edges.

## 6. Problem B: Lightest Tree with Total **Strictly Greater** Than MST

For a swap to produce a sum **strictly greater than `W`**, we need:

`W+w(e)−w(f)>W` ⇔ `w(f)<w(e)`.

Among path edges `f` satisfying `w(f)<w(e)`, we want to remove the one with the **largest** weight to achieve the **smallest positive increase**.

Define:

`L(e) = max { w(f) : f∈P_T(u,v), w(f)<w(e) }`.

If this set is non-empty:

`C_strict(e) = W + w(e) − L(e) > W`.

If no `f` on `P` is strictly lighter than `w(e)`, edge `e` **cannot produce** a strict tree in one swap.

Taking the minimum over all `C_strict` yields the **strict second-best weight**. Starting from any MST, the spanning-tree basis exchange theorem guarantees the smallest total strictly above `W` is reachable via a **single edge swap** whenever such a tree exists; there is no need to enumerate all spanning trees.

### 6.1. Two Cases the Algorithm Must Separate

Since `w(e)>=M(e)`, there are only two cases:

- **`w(e)>M(e)`**: every edge on `P` is strictly lighter than `e`; hence `L(e)=M(e)`. Drop the max edge as usual.
- **`w(e)==M(e)`**: dropping a max edge leaves total **equal to `W`**, invalid for strict. We must find the **largest weight on the path *strictly less than* `M`**.

This second value is the **second distinct maximum**, **not** the second element in sorted edge order when duplicates exist.

### 6.2. Crucial Counterexample

An MST path has edge weights `[5,5,3,1]`; non-tree edge `e` has weight 5.

- Dropping a weight-5 edge: `W+5−5=W` ⇒ gives another MST.
- Dropping weight-3 edge: `W+5−3=W+2` ⇒ best strict candidate via `e`.
- If you only tracked the two heaviest edges **including duplicates**, you would store `5` and `5`, missing `3` ⇒ **missing** the strict tree.

Therefore optimal LCA queries must track the **two largest distinct weight values**, not the top two heaviest edge IDs regardless of ties.

### 6.3. When No Strict Second Exists

Triangle `[1,1,1]`: every spanning tree weighs 2, so no tree weighs `>2`.

A graph that is already a tree of `n−1` edges: also has no strict second, and furthermore has **no different tree** at all.

Problems may require distinguishing these two reasons for "none"; return distinct statuses if needed.

## 7. Five-Vertex Example with Equal Weights

Undirected graph `V={0,1,2,3,4}` with edge IDs as follows:

| ID | Endpoints | w | Notes |
|---|---|---:|---|
| A | 0—1 | 1 | Initial MST |
| B | 1—2 | 2 | Initial MST |
| C | 2—3 | 2 | Initial MST |
| D | 3—4 | 4 | Initial MST |
| E | 0—2 | 2 | Swappable keeping sum |
| F | 1—3 | 3 | Can form strict candidate |
| G | 0—3 | 4 | Non-tree edge |
| H | 2—4 | 4 | Swappable keeping sum |
| I | 0—4 | 6 | Non-tree edge |
| J | 1—4 | 5 | Non-tree edge |
| K | 2—2 | −20 | Self-loop, never chosen |
| L | 0—1 | 1 | Parallel to A, same weight |

Kruskal sorting ascending by weight, breaking ties by input position, chooses:

`T={A,B,C,D}`; `W=1+2+2+4=9`.

### 7.1. Swapping Edge E

Path in `T` between 0 and 2:

`0 --A(1)-- 1 --B(2)-- 2`.

Edge `E` weighs 2:

- Drop **B** (weight 2): `9+2−2=9` ⇒ tree `{A,C,D,E}` is another MST.
- Drop **A** (weight 1): `9+2−1=10` ⇒ tree `{B,C,D,E}` is heavier than MST by one.

The **exact same edge `E`** can yield both a "different" result and a "strict" result by dropping two different path edges.

### 7.2. Swapping Parallel Edge L

`L` weighs 1, path `0→1` has only `A` of weight 1. Swapping `+L−A` gives **another MST of total 9**, yet no edge on the path is strictly lighter than 1 to produce a strict tree via `L`.

### 7.3. Complete Results

- Initial MST: **9**.
- Lightest different tree: **9**.
- Lightest tree **strictly greater than 9**: **10**.
- Number of distinct MSTs by edge ID: **8**.
- Total valid spanning trees in the multigraph: **175**.

These counts are verified by the brute-force oracle, while the actual algorithm needs only two path comparisons.

## 8. Easy-to-Follow Method: Kruskal + Tree Path Scan per Non-Tree Edge

First run **Kruskal + DSU** to build an MST/MSF and mark `inTree[id]=true` for chosen edges. Then build an adjacency list **using only chosen edges**.

For each edge `e` outside the MST:

1. If self-loop, skip.
2. Run BFS/DFS on the tree containing `u,v` to record `parent` and `viaEdge`, i.e., **the tree edge used to reach each vertex**.
3. Backtrack from `v` to `u`, scanning edges on the path to find:
   - `maxId`: edge with max weight, breaking ties by smallest ID.
   - `lessId`: edge with largest weight **strictly less than `w(e)`**, breaking ties by smallest ID.
4. Update candidates:
   - `different = W+w(e)-w(maxId)`.
   - `strict = W+w(e)-w(lessId)` if `lessId` exists.
5. Keep **added and removed edge IDs** if the problem asks to print the new tree.

**Why does BFS work even with negative edges?** Here BFS only finds the **unique path in a tree**, rather than optimizing path weights. In an acyclic tree, the structural path between `u` and `v` is unique.

### 8.1. Explicit Tie-Breaking

When multiple swaps achieve the same total, the code below prefers:

- Lower new tree cost.
- On tie, smaller **added edge ID**.
- Still tied, smaller **removed edge ID**.

For equal weights along a path, `max`/`less` also prefer the smallest ID. Tie-breaking only keeps output deterministic; **it never changes optimal values**.

### 8.2. Complexity

- Kruskal: `O(E log E + V + E α(V))`.
- Building tree/forest adjacency list: `O(V)`.
- Each non-tree edge scans a path via BFS, worst-case `O(V)`.
- Total time: **`O(E log E + EV)`**.
- Auxiliary space: **`O(V+E)`**.

When vertex and edge counts are moderate, this approach is straightforward to prove and serves as an **implementation oracle** for the faster LCA version.

## 9. Java 17 — Edge Swaps with Witnesses

Save as **`MstSwapWithWitnessDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class MstSwapWithWitnessDemo {
    record Edge(int u, int v, long w, String name) {}
    record Arc(int to, int edgeId) {}
    record Swap(int add, int remove, long cost) {}
    record Result(long base, int components,
                  List<String> mstNames, Swap different, Swap strict) {}

    static final class DSU {
        int[] p, size;
        int count;

        DSU(int n) {
            p = new int[n];
            size = new int[n];
            count = n;
            for (int i = 0; i < n; i++) {
                p[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            if (p[x] != x) p[x] = find(p[x]);
            return p[x];
        }

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) return false;
            if (size[a] < size[b]) {
                int tmp = a;
                a = b;
                b = tmp;
            }
            p[b] = a;
            size[a] += size[b];
            count--;
            return true;
        }
    }

    static Swap better(Swap old, Swap next) {
        if (old == null || next.cost() < old.cost()
                || (next.cost() == old.cost()
                    && (next.add() < old.add()
                        || (next.add() == old.add()
                            && next.remove() < old.remove())))) {
            return next;
        }
        return old;
    }

    static Result solve(int n, Edge[] edges) {
        if (n < 0) throw new IllegalArgumentException("Negative n");
        for (Edge e : edges) {
            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException("Invalid endpoint");
            }
        }

        Integer[] ids = new Integer[edges.length];
        for (int i = 0; i < ids.length; i++) ids[i] = i;
        Arrays.sort(ids, (a, b) -> {
            int cmp = Long.compare(edges[a].w(), edges[b].w());
            return cmp != 0 ? cmp : Integer.compare(a, b);
        });

        DSU dsu = new DSU(n);
        boolean[] inTree = new boolean[edges.length];
        List<Integer> selected = new ArrayList<>();
        long total = 0L;

        for (int id : ids) {
            Edge e = edges[id];
            if (dsu.union(e.u(), e.v())) {
                inTree[id] = true;
                selected.add(id);
                total = Math.addExact(total, e.w());
            }
        }

        List<List<Arc>> tree = new ArrayList<>();
        for (int i = 0; i < n; i++) tree.add(new ArrayList<>());
        for (int id : selected) {
            Edge e = edges[id];
            tree.get(e.u()).add(new Arc(e.v(), id));
            tree.get(e.v()).add(new Arc(e.u(), id));
        }

        Swap different = null, strict = null;

        for (int enter = 0; enter < edges.length; enter++) {
            if (inTree[enter]) continue;
            Edge e = edges[enter];
            if (e.u() == e.v()) continue;

            int[] parent = new int[n];
            int[] via = new int[n];
            Arrays.fill(parent, -1);
            Arrays.fill(via, -1);

            ArrayDeque<Integer> queue = new ArrayDeque<>();
            parent[e.u()] = e.u();
            queue.addLast(e.u());

            while (!queue.isEmpty() && parent[e.v()] == -1) {
                int u = queue.removeFirst();
                for (Arc arc : tree.get(u)) {
                    int v = arc.to();
                    if (parent[v] == -1) {
                        parent[v] = u;
                        via[v] = arc.edgeId();
                        queue.addLast(v);
                    }
                }
            }

            if (parent[e.v()] == -1) {
                throw new IllegalStateException("No path in forest");
            }

            int maxId = -1, lessId = -1;
            for (int at = e.v(); at != e.u(); at = parent[at]) {
                int id = via[at];
                long weight = edges[id].w();

                if (maxId == -1 || weight > edges[maxId].w()
                        || (weight == edges[maxId].w()
                            && id < maxId)) {
                    maxId = id;
                }

                if (weight < e.w()
                        && (lessId == -1
                            || weight > edges[lessId].w()
                            || (weight == edges[lessId].w()
                                && id < lessId))) {
                    lessId = id;
                }
            }

            if (maxId == -1 || e.w() < edges[maxId].w()) {
                throw new IllegalStateException("Bad initial MST");
            }

            long delta = Math.subtractExact(e.w(), edges[maxId].w());
            long cost = Math.addExact(total, delta);
            different = better(different, new Swap(enter, maxId, cost));

            if (lessId != -1) {
                long strictDelta = Math.subtractExact(
                        e.w(), edges[lessId].w());
                long strictCost = Math.addExact(total, strictDelta);
                if (strictCost <= total) {
                    throw new IllegalStateException("Bad strict candidate");
                }
                strict = better(strict,
                        new Swap(enter, lessId, strictCost));
            }
        }

        List<String> names = new ArrayList<>();
        for (int id : selected) names.add(edges[id].name());
        return new Result(total, dsu.count, List.copyOf(names),
                different, strict);
    }

    static String show(Swap swap, Edge[] edges) {
        if (swap == null) return "none";
        return swap.cost() + " via +" + edges[swap.add()].name()
                + " -" + edges[swap.remove()].name();
    }

    static String weight(Swap swap) {
        return swap == null ? "none" : Long.toString(swap.cost());
    }

    static Edge[] sample() {
        return new Edge[]{
            new Edge(0, 1, 1, "A"),
            new Edge(1, 2, 2, "B"),
            new Edge(2, 3, 2, "C"),
            new Edge(3, 4, 4, "D"),
            new Edge(0, 2, 2, "E"),
            new Edge(1, 3, 3, "F"),
            new Edge(0, 3, 4, "G"),
            new Edge(2, 4, 4, "H"),
            new Edge(0, 4, 6, "I"),
            new Edge(1, 4, 5, "J"),
            new Edge(2, 2, -20, "K"),
            new Edge(0, 1, 1, "L")
        };
    }

    public static void main(String[] args) {
        Edge[] data = sample();
        Result r = solve(5, data);

        System.out.println("MST cost: " + r.base());
        System.out.println("MST edges: " + r.mstNames());
        System.out.println("Different: " + show(r.different(), data));
        System.out.println("Strict: " + show(r.strict(), data));
        System.out.println("Unique: "
                + (r.different() == null || r.different().cost() > r.base()));

        Edge[] allEqual = {
            new Edge(0, 1, 1, "A"),
            new Edge(1, 2, 1, "B"),
            new Edge(0, 2, 1, "C")
        };
        Result eq = solve(3, allEqual);
        System.out.println("All equal: base=" + eq.base()
                + ", different=" + weight(eq.different())
                + ", strict=" + weight(eq.strict()));

        Edge[] unique = {
            new Edge(0, 1, 1, "A"),
            new Edge(1, 2, 1, "B"),
            new Edge(0, 2, 2, "C")
        };
        Result un = solve(3, unique);
        System.out.println("Repeated weights, unique: base="
                + un.base() + ", different=" + weight(un.different())
                + ", strict=" + weight(un.strict()));

        Edge[] disconnected = {
            new Edge(0, 1, 1, "A"),
            new Edge(1, 2, 2, "B"),
            new Edge(0, 2, 2, "C"),
            new Edge(3, 4, 5, "D"),
            new Edge(3, 4, 5, "E")
        };
        Result forest = solve(5, disconnected);
        System.out.println("Disconnected: components="
                + forest.components() + ", MSF=" + forest.base()
                + ", different=" + weight(forest.different())
                + ", strict=" + weight(forest.strict()));
    }
}
```

Run:

```bash
javac -encoding UTF-8 MstSwapWithWitnessDemo.java
java MstSwapWithWitnessDemo
```

Stdout:

```text
MST cost: 9
MST edges: [A, B, C, D]
Different: 9 via +E -B
Strict: 10 via +E -A
Unique: false
All equal: base=2, different=2, strict=none
Repeated weights, unique: base=2, different=3, strict=3
Disconnected: components=2, MSF=8, different=8, strict=9
```

### 9.1. Explaining State and Reconstruction

DSU selects the MST/MSF; `inTree[id]` distinguishes originally chosen edges. BFS on forest `T` records `parent[v]` and `via[v]` as the **tree edge ID** reaching `v`. Walking backward from destination to source inspects each edge on the path once.

`Swap(add,remove,cost)` is the **witness**. To actually construct the new tree: take the initial MST edge list, remove `remove`, add `add`, and verify `n−1` (or `n−k`) edges and acyclicity.

### 9.2. Why Can't the Negative Self-Loop Help?

Edge `K=(2,2,-20)` sorts first, yet `DSU.union(2,2)` returns false. When examining non-tree edges, the code also skips `u==v`. There is no valid way to pull `-20` into the MST.

### 9.3. Safe Arithmetic

Use `Long.compare` when sorting, and `Math.subtractExact` / `Math.addExact` when summing totals or swapping edges. If inputs allow totals beyond `long`, switch to `BigInteger`. Never use `(int)(w1-w2)` as a comparator since it can overflow.

## 10. Query Optimization: LCA and Top Two **Distinct Values**

Re-scanning tree paths for each non-tree edge takes `O(EV)`. For large `n,m`, preprocess **binary lifting** on `T` (or each tree of the MSF) to answer in `O(log V)`:

`topTwoDistinct(u,v) = the TWO LARGEST DISTINCT weights on P_T(u,v)`.

For example, path `[7,7,5,3]` has `first=7`, `second=5`. Path `[7,7,7]` has `first=7` and **no `second`**.

### 10.1. Ancestor Tables

Pick a root in each component and store:

- `depth[v]`: depth in the forest.
- `up[k][v]`: ancestor of `v` after `2^k` edges (root points to itself).
- `top[k][v]`: two **distinct** largest values along the upward segment of `2^k` edges from `v`; empty at root.

Merge recurrence:

`up[k][v] = up[k−1][ up[k−1][v] ]`.

`top[k][v] = merge(top[k−1][v],top[k−1][up[k−1][v]])`.

The `merge` function keeps the two **distinct** largest values across the union of segments.

### 10.2. LCA Query

1. If the two vertices lie in different components ⇒ no path.
2. Lift the deeper vertex to match depth, **merging `top` over the jumped segments**.
3. If they meet, return the accumulated `top`.
4. Otherwise, from largest `k` down to 0, whenever `up[k][u]!=up[k][v]`, lift both and merge both segments' `top`.
5. Finally merge the two edges stepping up to the LCA.

After `O(log V)` steps, we obtain `first` and `second`.

### 10.3. Formula for Each Non-Tree Edge

Given non-tree edge `e` of weight `w`, and the path's `top`:

- If `w<first` ⇒ the initial MST was wrong or the query has a bug.
- `different = W+w−first`.
- If `w>first` ⇒ `strict=W+w−first`.
- If `w==first && second exists` ⇒ `strict=W+w−second`.
- If `w==first && second does not exist` ⇒ no strict candidate via `e`.

If replaced edge IDs must also be printed, store IDs alongside weights in `top` or walk the tree path **once at the very end** to recover the ID for the single best `e`.

### 10.4. Complexity

- Building Kruskal MST: `O(ElogE + V + Eα(V))`.
- Building binary lifting tables: `O(VlogV)`.
- Each non-tree edge queries in `O(logV)`, totaling `O(ElogV)`.
- Total **`O(ElogE + (V+E)logV)`**.
- Memory **`O(E+VlogV)`**.

Never use `0` or `Long.MIN_VALUE` as a sentinel for max if weights can reach `long`'s extreme negative end; use **existence flags**.

## 11. Java 17 — Binary Lifting for Second-Best

Save as **`MstPathTopTwoLcaDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class MstPathTopTwoLcaDemo {
    record Edge(int u, int v, long w) {}
    record Arc(int to, long weight) {}
    record Result(long base, int components, Long different, Long strict) {}

    static final class DSU {
        int[] p, sz;
        int count;
        DSU(int n) {
            p = new int[n];
            sz = new int[n];
            count = n;
            for (int i = 0; i < n; i++) {
                p[i] = i;
                sz[i] = 1;
            }
        }
        int find(int x) {
            if (p[x] != x) p[x] = find(p[x]);
            return p[x];
        }
        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) return false;
            if (sz[a] < sz[b]) {
                int t = a; a = b; b = t;
            }
            p[b] = a;
            sz[a] += sz[b];
            count--;
            return true;
        }
    }

    static final class TopTwo {
        boolean hasFirst, hasSecond;
        long first, second;

        void add(long w) {
            if (!hasFirst) {
                hasFirst = true;
                first = w;
                return;
            }
            if (w == first || (hasSecond && w == second)) return;
            if (w > first) {
                second = first;
                hasSecond = true;
                first = w;
            } else if (!hasSecond || w > second) {
                second = w;
                hasSecond = true;
            }
        }

        void merge(TopTwo other) {
            if (other.hasFirst) add(other.first);
            if (other.hasSecond) add(other.second);
        }
    }

    static TopTwo path(int a, int b, int[] depth,
                       int[] component, int[][] up, TopTwo[][] top) {
        if (component[a] != component[b]) {
            throw new IllegalArgumentException("Different components");
        }
        TopTwo answer = new TopTwo();
        if (depth[a] < depth[b]) {
            int t = a; a = b; b = t;
        }

        int difference = depth[a] - depth[b];
        for (int k = 0; k < up.length; k++) {
            if (((difference >>> k) & 1) != 0) {
                answer.merge(top[k][a]);
                a = up[k][a];
            }
        }
        if (a == b) return answer;

        for (int k = up.length - 1; k >= 0; k--) {
            if (up[k][a] != up[k][b]) {
                answer.merge(top[k][a]);
                answer.merge(top[k][b]);
                a = up[k][a];
                b = up[k][b];
            }
        }
        answer.merge(top[0][a]);
        answer.merge(top[0][b]);
        return answer;
    }

    static Result solve(int n, Edge[] edges) {
        if (n < 0) throw new IllegalArgumentException("Negative n");
        for (Edge e : edges) {
            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException("Invalid endpoint");
            }
        }

        Integer[] sorted = new Integer[edges.length];
        for (int i = 0; i < sorted.length; i++) sorted[i] = i;
        Arrays.sort(sorted, (a, b) -> {
            int cmp = Long.compare(edges[a].w(), edges[b].w());
            return cmp != 0 ? cmp : Integer.compare(a, b);
        });

        DSU dsu = new DSU(n);
        boolean[] inTree = new boolean[edges.length];
        List<List<Arc>> tree = new ArrayList<>();
        for (int v = 0; v < n; v++) tree.add(new ArrayList<>());

        long base = 0L;
        for (int id : sorted) {
            Edge e = edges[id];
            if (dsu.union(e.u(), e.v())) {
                inTree[id] = true;
                base = Math.addExact(base, e.w());
                tree.get(e.u()).add(new Arc(e.v(), e.w()));
                tree.get(e.v()).add(new Arc(e.u(), e.w()));
            }
        }

        int levels = 1;
        while ((1L << levels) <= Math.max(1L, (long) n)) levels++;

        int[][] up = new int[levels][n];
        TopTwo[][] top = new TopTwo[levels][n];
        int[] depth = new int[n];
        int[] component = new int[n];
        Arrays.fill(component, -1);
        for (int v = 0; v < n; v++) top[0][v] = new TopTwo();

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int root = 0; root < n; root++) {
            if (component[root] >= 0) continue;
            component[root] = root;
            up[0][root] = root;
            queue.addLast(root);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Arc arc : tree.get(u)) {
                    int v = arc.to();
                    if (component[v] >= 0) continue;
                    component[v] = root;
                    depth[v] = depth[u] + 1;
                    up[0][v] = u;
                    top[0][v].add(arc.weight());
                    queue.addLast(v);
                }
            }
        }

        for (int k = 1; k < levels; k++) {
            for (int v = 0; v < n; v++) {
                int mid = up[k - 1][v];
                up[k][v] = up[k - 1][mid];
                TopTwo t = new TopTwo();
                t.merge(top[k - 1][v]);
                t.merge(top[k - 1][mid]);
                top[k][v] = t;
            }
        }

        Long different = null, strict = null;
        for (int i = 0; i < edges.length; i++) {
            if (inTree[i]) continue;
            Edge e = edges[i];
            if (e.u() == e.v()) continue;

            TopTwo t = path(e.u(), e.v(),
                    depth, component, up, top);
            if (!t.hasFirst || e.w() < t.first) {
                throw new IllegalStateException("Not an MST");
            }

            long diff = Math.addExact(base,
                    Math.subtractExact(e.w(), t.first));
            if (different == null || diff < different) different = diff;

            Long removed = null;
            if (e.w() > t.first) {
                removed = t.first;
            } else if (t.hasSecond) {
                removed = t.second;
            }
            if (removed != null) {
                long candidate = Math.addExact(base,
                        Math.subtractExact(e.w(), removed));
                if (candidate <= base) {
                    throw new IllegalStateException("Invalid strict swap");
                }
                if (strict == null || candidate < strict) strict = candidate;
            }
        }

        return new Result(base, dsu.count, different, strict);
    }

    static String show(Long x) {
        return x == null ? "none" : x.toString();
    }

    static Edge[] sample() {
        return new Edge[]{
            new Edge(0, 1, 1), new Edge(1, 2, 2),
            new Edge(2, 3, 2), new Edge(3, 4, 4),
            new Edge(0, 2, 2), new Edge(1, 3, 3),
            new Edge(0, 3, 4), new Edge(2, 4, 4),
            new Edge(0, 4, 6), new Edge(1, 4, 5),
            new Edge(2, 2, -20), new Edge(0, 1, 1)
        };
    }

    public static void main(String[] args) {
        Result r = solve(5, sample());
        System.out.println("LCA MST cost: " + r.base());
        System.out.println("LCA components: " + r.components());
        System.out.println("Different minimum: " + show(r.different()));
        System.out.println("Strict second: " + show(r.strict()));
        System.out.println("Unique MST: "
                + (r.different() == null || r.different() > r.base()));

        Edge[] equal = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 1),
            new Edge(0, 2, 1)
        };
        System.out.println("All equal strict: "
                + show(solve(3, equal).strict()));

        Edge[] onlyTree = {
            new Edge(0, 1, 3),
            new Edge(1, 2, 4)
        };
        System.out.println("Only-tree different: "
                + show(solve(3, onlyTree).different()));
    }
}
```

Run:

```bash
javac -encoding UTF-8 MstPathTopTwoLcaDemo.java
java MstPathTopTwoLcaDemo
```

Stdout:

```text
LCA MST cost: 9
LCA components: 1
Different minimum: 9
Strict second: 10
Unique MST: false
All equal strict: none
Only-tree different: none
```

### 11.1. Why Does `TopTwo` Use Two Boolean Flags?

Any `long`, including `0` and `Long.MIN_VALUE`, can be a real edge weight. Flags `hasFirst` and `hasSecond` track whether one or two distinct values exist, avoiding **weight-value** sentinels.

When encountering a weight equal to `first` or `second`, `TopTwo.add` **skips it** so duplicate maximums are never stored.

### 11.2. Preserving Segment Info During Jumps

Whenever lifting an ancestor from `u` to `up[k][u]`, `path` also merges `top[k][u]`. Updating `up` without merging `top` would drop edges on the jumped segment from max and second-max tracking, breaking the strict condition.

### 11.3. Scope of Applicability

This program returns only the **weights** of the different and strict solutions; the previous program also returns **swapped edge IDs**. If you need strict edge lists after LCA, store IDs alongside weights or trace the tree path once at the end for the winning edge pair.

## 12. Detecting Non-Unique MST by **Equal-Weight Groups**

If you only want to check whether an MST/MSF is unique, LCA is unnecessary. Process Kruskal by **groups of edges sharing the same weight `w`**.

When processing weight group `w`, the global DSU must reflect only connectivity from edges **strictly lighter than `w`**.

1. Do not union any edge of group `w` yet.
2. For each `e=(u,v)` in the group, get `ru=find(u)`, `rv=find(v)` using the current DSU.
3. If `ru==rv`, this edge connects no new groups; exclude it from group `w`'s tie check.
4. Otherwise, add edge `(ru,rv)` to a **temporary multigraph**, retaining parallel edges by ID.
5. If the temporary graph contains a **cycle** (including a 2-edge parallel cycle), multiple equal-weight choices exist to join the groups ⇒ multiple MSTs/MSFs exist.
6. Only after checking **the entire group**, union all edges of the group into the global DSU; advance to the next `w`.

**Common mistake:** unioning each edge of group `w` immediately before checking subsequent edges. That can erase evidence of cycles among **equal-weight** alternatives and falsely report uniqueness.

Example triangle `1,1,1`: group `w=1`'s temporary graph has a cycle ⇒ multiple MSTs. Triangle `1,1,2`: group `w=1` forms an acyclic path, and group `w=2` has endpoints already in the same component ⇒ unique MST.

This method returns **boolean uniqueness**, not the **strict second-best** weight directly; strict still needs tree-path weights.

## 13. Independent Oracle: Brute-Forcing Spanning Forests on Small Graphs

For small `n,m`, enumerate all edge subsets to verify three quantities:

- `minimum`: optimal MST/MSF total.
- `minimumForests`: count of distinct spanning forests by **edge ID** achieving the optimum.
- `strictSecond`: smallest total **strictly greater than `minimum`**.
- `validForests`: total count of valid spanning forests in the input.

Compute original connected components `k` (union all edges in a DSU). A full spanning forest must have exactly **`n−k` edges**, no cycles, and `k` components afterward.

Every subset meeting these criteria is a full spanning forest, even with isolated vertices. Counting subsets by ID treats parallel edges as distinct choices.

### 13.1. Java 17 — Brute-Force Oracle with Ties and Strict Second

Save as **`MstExchangeBruteOracleDemo.java`**:

```java
public class MstExchangeBruteOracleDemo {
    record Edge(int u, int v, long w) {}
    record Result(int components, long minimum, long minCount,
                  Long strict, long validCount) {}

    static final class DSU {
        int[] p, sz;
        int count;

        DSU(int n) {
            p = new int[n];
            sz = new int[n];
            count = n;
            for (int i = 0; i < n; i++) {
                p[i] = i;
                sz[i] = 1;
            }
        }

        int find(int x) {
            if (p[x] != x) p[x] = find(p[x]);
            return p[x];
        }

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) return false;
            if (sz[a] < sz[b]) {
                int t = a; a = b; b = t;
            }
            p[b] = a;
            sz[a] += sz[b];
            count--;
            return true;
        }
    }

    static Result solve(int n, Edge[] edges) {
        if (n < 0 || edges.length > 18) {
            throw new IllegalArgumentException(
                    "Small graphs: n>=0, m<=18");
        }

        DSU original = new DSU(n);
        for (Edge e : edges) {
            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException("Invalid endpoint");
            }
            original.union(e.u(), e.v());
        }

        int k = original.count;
        int need = n - k;
        int masks = 1 << edges.length;

        boolean found = false;
        long best = 0L, minCount = 0L, valid = 0L;
        Long second = null;

        for (int mask = 0; mask < masks; mask++) {
            if (Integer.bitCount(mask) != need) continue;

            DSU chosen = new DSU(n);
            boolean cycle = false;
            long total = 0L;

            for (int i = 0; i < edges.length; i++) {
                if ((mask & (1 << i)) == 0) continue;
                Edge e = edges[i];
                if (!chosen.union(e.u(), e.v())) {
                    cycle = true;
                    break;
                }
                total = Math.addExact(total, e.w());
            }

            if (cycle || chosen.count != k) continue;
            valid++;

            if (!found || total < best) {
                if (found) second = best;
                best = total;
                minCount = 1;
                found = true;
            } else if (total == best) {
                minCount++;
            } else if (second == null || total < second) {
                second = total;
            }
        }

        if (!found) {
            throw new IllegalStateException(
                    "Finite graph has a spanning forest");
        }
        return new Result(k, best, minCount, second, valid);
    }

    static String show(Long value) {
        return value == null ? "none" : value.toString();
    }

    static Edge[] sample() {
        return new Edge[]{
            new Edge(0, 1, 1), new Edge(1, 2, 2),
            new Edge(2, 3, 2), new Edge(3, 4, 4),
            new Edge(0, 2, 2), new Edge(1, 3, 3),
            new Edge(0, 3, 4), new Edge(2, 4, 4),
            new Edge(0, 4, 6), new Edge(1, 4, 5),
            new Edge(2, 2, -20), new Edge(0, 1, 1)
        };
    }

    public static void main(String[] args) {
        Result main = solve(5, sample());
        System.out.println("Brute minimum: " + main.minimum());
        System.out.println("Brute MST count: " + main.minCount());
        System.out.println("Brute strict second: " + show(main.strict()));
        System.out.println("Brute valid trees: " + main.validCount());

        Edge[] equal = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 1),
            new Edge(0, 2, 1)
        };
        Result eq = solve(3, equal);
        System.out.println("Equal triangle: min=" + eq.minimum()
                + ", count=" + eq.minCount()
                + ", strict=" + show(eq.strict()));

        Edge[] unique = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 1),
            new Edge(0, 2, 2)
        };
        Result un = solve(3, unique);
        System.out.println("Tie but unique: min=" + un.minimum()
                + ", count=" + un.minCount()
                + ", strict=" + show(un.strict()));

        Edge[] disconnected = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 2),
            new Edge(0, 2, 2),
            new Edge(3, 4, 5),
            new Edge(3, 4, 5)
        };
        Result forest = solve(5, disconnected);
        System.out.println("Disconnected: components="
                + forest.components() + ", min=" + forest.minimum()
                + ", count=" + forest.minCount()
                + ", strict=" + show(forest.strict()));
    }
}
```

Run:

```bash
javac -encoding UTF-8 MstExchangeBruteOracleDemo.java
java MstExchangeBruteOracleDemo
```

Stdout:

```text
Brute minimum: 9
Brute MST count: 8
Brute strict second: 10
Brute valid trees: 175
Equal triangle: min=2, count=3, strict=none
Tie but unique: min=2, count=1, strict=3
Disconnected: components=2, min=8, count=4, strict=9
```

### 13.2. Why Not Only Compare Kruskal with LCA?

Both could be **wrong together** if both share a flawed "second max" formula or both drop parallel edges. Brute force uses neither path max nor LCA, making it an **algorithmically independent** oracle.

On the sample input, there are **8 MSTs of weight 9**, yet strict second has sum **10**. Blindly taking "the second tree in weight order" when ties exist would return 9, failing if strict is required.

### 13.3. Brute-Force Limits

There are `2^m` edge subsets. For each subset, the code builds an `O(n)` DSU and tests up to `m` edges. Upper bound:

`O(2^m (n + m α(n)))` time, `O(n+m)` auxiliary space.

The `m<=18` cap is a **demo/testing guard**, not an MST existence constraint. For large `m`, use edge swapping/LCA.

## 14. Proving Results and Verifying Witnesses

### 14.1. Correctness of a Single Swap

`T` is a tree; adding non-tree edge `e` creates one unique cycle. Deleting `f` on `P` breaks the cycle while keeping connectivity; new sum is `W+w(e)-w(f)`. Since `e` has a different ID from edges in `T`, the new edge set definitely differs from `T`.

### 14.2. Correctness of the "Different" Candidate

For fixed `e`, dropping a heaviest edge on `P` minimizes the sum over all swaps using `e`. Scanning all non-tree edges covers all elementary exchanges. By the spanning-tree basis exchange property, an optimal alternative tree can be reached among trees **one swap away** from `T`; hence taking the min gives `different`.

### 14.3. Correctness of the "Strict" Candidate

A swap increases the sum iff `w(f)<w(e)`. Among valid `f`, picking the heaviest `f` minimizes the positive increase. Scanning all non-tree `e` picks the smallest positive increase. The corresponding exchange theorem guarantees the smallest strictly heavier spanning tree is reachable in one swap whenever a heavier tree exists.

If no `C_strict` exists, no tree has sum `>W`. This does not imply no different tree exists: there may be many equal-weight MSTs.

### 14.4. Verifying Real Edge IDs

For a witness `(+e,−f)`:

1. `e` belongs to input, **not to `T`**.
2. `f` belongs to `T`.
3. `f` lies on path `P_T(e.u,e.v)`.
4. `T'=T+e−f` has exactly `n−1` (or `n−k`) edges.
5. DSU over `T'` confirms acyclicity and exact component count.
6. Total of `T'` equals `W+w(e)−w(f)`.

Checking only cost while skipping witness verification can let code print the right sum with invalid edge lists.

## 15. Many Ties Do Not Mean Multiple MSTs

Triangle `1,1,2` has two equal minimum-weight edges yet a **unique** MST. What governs uniqueness is whether there exists a non-tree edge `e` such that:

`w(e)=maxWeight(P_T(e.u,e.v))`.

Conversely, all distinct weights ⇒ unique MST, while the converse is **false**.

If only boolean uniqueness is needed, Kruskal with equal-weight groups from Section 12 is usually better than full LCA. If an **actual second tree** and **strict second** are needed, use edge swapping.

## 16. Common Pitfalls

### Pitfall 1 — Confusing "Different Tree" with "Strict Second"

A tree differing by ID while summing to `W` is valid for **different**, invalid for **strictly heavier**.

### Pitfall 2 — Storing Two Heaviest Edges Including Duplicate Weights

Path `[7,7,5]` with `e` of weight 7 needs edge 5 dropped for a +2 increase. Two weight-7 edge IDs lack the needed data.

### Pitfall 3 — Skipping Edge `e` When `w(e)==maxPath`

`e` can still yield a strict candidate by dropping an edge **strictly lighter than max** on the path.

### Pitfall 4 — Removing an Edge Not on the Cycle

Removing a wrong `f` off the path disconnects the tree while leaving the cycle intact.

### Pitfall 5 — Treating Negative Self-Loops as Useful Edges

Self-loops cannot enter a spanning tree/MSF despite negative cost.

### Pitfall 6 — Collapsing Parallel Edges

In a multigraph, edges sharing endpoints with different IDs are distinct choices that can yield distinct MSTs.

### Pitfall 7 — Using 0 as a Max Sentinel

On all-negative paths, 0 is not a valid max; use `hasFirst/hasSecond` flags.

### Pitfall 8 — Using `Long.MIN_VALUE` as a "No Weight" Sentinel

`Long.MIN_VALUE` can be a **real edge weight**. Existence flags or `Optional` types are safe.

### Pitfall 9 — Using Subtraction in Comparators

`w1-w2` can overflow. Use `Long.compare`.

### Pitfall 10 — Skipping Overflow Checks When Computing Swapped Sums

Use `Math.addExact`, `Math.subtractExact`, or `BigInteger`, especially with weights near machine limits.

### Pitfall 11 — Computing LCA on the Original Cyclic Graph

LCA and unique paths only make sense on the **chosen tree/forest**, never directly on the original graph.

### Pitfall 12 — Lifting Ancestors Without Merging Segment Tops

Each `2^k` jump must combine edge data traversed; forgetting this drops max and second-max values.

### Pitfall 13 — Concluding Uniqueness Solely from Duplicate Weights

Equal weights do not guarantee an exchange `w(e)==max(path)` exists. Check tree paths or Kruskal weight groups properly.

### Pitfall 14 — Sorting Kruskal by ID Before Weight

IDs only break ties when `w` is equal; sorting by ID first can build a **suboptimal tree**.

### Pitfall 15 — Not Handling Disconnected Graphs

Kruskal with `k>1` returns an MSF, not a graph-wide MST; swaps must stay within the same component.

### Pitfall 16 — Checking Only Edge Count and Calling It a Tree

`n−1` edges can still form a cycle and leave a vertex isolated. Verify connectivity and acyclicity.

### Pitfall 17 — Printing `Long.MAX_VALUE` When No Strict Solution Exists

This internal sentinel is dangerous; use `null`, `OptionalLong`, or an explicit `none` status.

### Pitfall 18 — Counting MSTs by Counting Ties During Sorting

MST count depends on cycle structure of equal-weight edges after DSU contraction, not raw tie counts.

### Pitfall 19 — Forgetting Original Edge IDs After Sorting

When printing witness `+e−f`, use **original IDs**, not sorted array indices.

### Pitfall 20 — Comparing Edge Lists in Different Orders and Calling Them Different Trees

Two lists with different orders yet identical ID sets represent **the exact same tree**. Normalize by ID set.

## 17. Test Suite Covering All Semantics

| Case | MST/MSF minimum | Different | Strict |
|---|---:|---:|---:|
| Triangle `1,1,1` | 2 | 2 | None |
| Triangle `1,1,2` | 2 | 3 | 3 |
| 5-vertex graph with ties, loop, parallel | 9 | 9 | 10 |
| Graph already a tree with edges `3,4` | 7 | None | None |
| Two parallel edges `−3,−3` on 2 vertices | −3 | −3 | None |
| Two parallel edges `−3,−2` on 2 vertices | −3 | −2 | −2 |
| One vertex, one self-loop `−100` | 0 | None | None |
| Sample 5-vertex, 2-component graph | MSF 8 | MSF 8 | MSF 9 |
| `n=3`, no edges | MSF 0 | None | None |
| Heavy bridge edge | Bridge mandatory | Swap only other edges | Per swappable edges |
| All weights distinct | Unique MST | `>W` if exists | `>W` if exists |

### 17.1. Independent Randomized Tests

Generate many graphs with small `n`, small `m`, weights in `−5..5`, **allowing repeated endpoint pairs, self-loops, and disconnected graphs**:

- Compute component count `k` from **all original edges**.
- Run Kruskal + tree path scan to get minimum, different, strict.
- Run Kruskal + LCA top-two distinct, compare costs.
- Brute-force all subsets of `n−k` edges, check structure, and get minimum, optimal MSF count, strict.
- If `minCount>1`, verify `different=minimum`; if `minCount==1`, verify `different=strict` or both null.
- Verify `strict > minimum` whenever present, never accepting equality.
- Verify witnesses actually form trees/forests with reported sums.

Testing negative weights and ties is **mandatory** to catch sentinel and second-max bugs.

## 18. Self-Study Exercises with Answers

### Exercise 1 — Adding an Edge to a Tree

Add a non-tree edge `e` to undirected tree `T`, `u≠v`. How many cycles does `T+e` have?

**Answer:** exactly one, formed by `e` and path `P_T(u,v)`.

### Exercise 2 — Edge-Removal Condition

After adding `e`, can any arbitrary old edge be removed?

**Answer:** no. You must remove an edge on `P_T(u,v)` to keep a connected acyclic tree.

### Exercise 3 — Sum Formula

MST `W=100`; add `e` of weight 9, drop `f` of weight 7. New total?

**Answer:** `100+9−7=102`.

### Exercise 4 — Non-Tree Edge Equals Max

MST `W=50`, `e` has weight 4 and path max equals 4. Does another MST exist?

**Answer:** yes, swap `e` for the weight-4 edge on the path, keeping total 50.

### Exercise 5 — Path Max

MST `W=20`, `e` has weight 8; path weights `[1,5,3]`. Different candidate?

**Answer:** `20+8−5=23`, which is also the best strict candidate via `e` because `e>max`.

### Exercise 6 — Second Distinct Max

MST `W=20`, `e` has weight 5, path `[5,5,3,1]`. Strict candidate?

**Answer:** `20+5−3=22`, not 20.

### Exercise 7 — All Values Equal

Path `[2,2,2]`, `e` has weight 2. Is there a strict candidate via `e`?

**Answer:** no; every edge removal leaves total `W`.

### Exercise 8 — All-Equal Triangle

How many MSTs does triangle `1,1,1` have? Strict second?

**Answer:** three MSTs, all summing to 2; strict does not exist.

### Exercise 9 — Tied Yet Unique

How many MSTs does triangle `1,1,2` have? Different cost?

**Answer:** one MST of cost 2, different cost 3.

### Exercise 10 — Self-Loop

Can edge `(2,2,-100)` be used as a new edge to create another spanning tree?

**Answer:** no; it is a self-loop, forms a cycle by itself, and connects no new vertices.

### Exercise 11 — Parallel Edges

Two edges with distinct IDs connect `0—1` both with weight 5, and the graph has two vertices. How many MSTs?

**Answer:** two MSTs by edge ID, each summing to 5.

### Exercise 12 — All-Negative Path

Path has weights `[-7,-3]`, non-tree `e` weighs `−2`. Which edge does the different candidate replace?

**Answer:** drop `−3`, the path max, giving increase `−2−(−3)=1`. Never use 0 as max.

### Exercise 13 — How Many Edges in an MSF?

Graph `n=9, k=3` components. How many edges does the MSF have?

**Answer:** `9−3=6`.

### Exercise 14 — MST When Disconnected?

Does a 2-component graph have a graph-wide MST?

**Answer:** no. Only an MSF exists as the union of each component's MST.

### Exercise 15 — LCA Ancestor Jumps

How many edges away from `v` is ancestor `up[k][v]`?

**Answer:** `2^k` edges; top edge info along that segment must be merged.

### Exercise 16 — Path-Scan Cost

If each non-tree edge runs BFS over the tree in `O(V)`, what is the worst-case query time?

**Answer:** `O(EV)`.

### Exercise 17 — LCA Cost

What are the preprocessing and per-query top-two times with binary lifting, and total with `m` non-tree edges?

**Answer:** `O(VlogV)` preprocessing, `O(logV)` per query; combined over `m` edges gives `O(ElogV)`.

### Exercise 18 — Detecting Unique

If every non-tree edge satisfies `w(e)>max(P_T(e.u,e.v))`, is the MST unique?

**Answer:** yes.

### Exercise 19 — Strict Condition Sign

A new candidate equals `W`. Should it be included in `strictSecond`?

**Answer:** no. Strict must satisfy **`candidate>W`**.

### Exercise 20 — Reconstruction

Witness returns `(+E,−A)`. How do you build the new tree?

**Answer:** from the MST edge set, remove ID `A` and add ID `E`; verify the new edge belongs to the graph, acyclicity, full spanning, and exact sum.

### Exercise 21 — Best Different MST

A graph has 8 MSTs of weight 9 and remaining trees start at weight 10. What are `different` and `strict`?

**Answer:** different **9**, strict **10**.

### Exercise 22 — Kruskal Weight Groups

When testing uniqueness, why must edges of the same weight group `w` not be unioned before analyzing the temporary graph?

**Answer:** early unions can hide competing equal-weight choices and erase proof of alternative MSTs.

## 19. Pre-Submission Checklist for Second-Best MST

1. Is the graph **undirected** or directed?
2. Does the problem ask for a **different edge set** or a **strictly larger total**?
3. Are you sure `G` is **connected** if calling it an MST? If not, MSF.
4. Are isolated vertices and `n=0/1` handled per contract?
5. Was the initial MST built correctly using Kruskal/Prim?
6. Do original edges have unique IDs, especially parallel edges?
7. Are self-loops excluded from swap candidates?
8. Was adjacency built from **`T`**, not the original graph?
9. Is the unique path `P_T(u,v)` found for each non-tree edge?
10. **Different:** drops max edge on `P`?
11. **Strict:** drops max edge **strictly lighter than** `w(e)`?
12. When `w(e)==max`, does it find the **second DISTINCT max**?
13. When no second distinct max exists, is the strict candidate via `e` skipped?
14. Can `different` equal `W`, while `strict` must be `>W`?
15. Does it return `none` when no different tree or no strict exists?
16. If printing trees, are edge-ID pairs `+e,−f` saved?
17. Is the new tree verified for edge count, connectivity, and acyclicity?
18. Is tie-breaking deterministic when multiple max/candidates tie?
19. Are subtraction comparators and `long` sum overflows avoided?
20. For large graphs, do you switch from `O(EV)` path scans to `O(ElogV)` LCA?
21. In `top-two`, are **two distinct values** tracked via existence flags?
22. Have all-equal triangle, tie-but-unique, negative, loop, parallel, tree-only, and disconnected cases been tested?
23. Has small-input output been cross-checked against brute force using **strict cost level**, not second tree in list?
24. Have co-optimal alternative MST, strictly second-best, and uniqueness conditions been explained clearly?

**Conclusion:** given an MST `T` of total `W`, each non-tree edge `e` creates one cycle when added to `T`. Removing an edge `f` on the path between `e`'s endpoints produces a new tree of total `W+w(e)−w(f)`. For the **lightest different tree**, drop a **heaviest edge** on the path. For the **lightest tree strictly heavier than `W`**, drop a **heaviest edge with weight strictly less than `w(e)`**; when `w(e)` equals the path max, that is the **second DISTINCT maximum weight**. Equal weights can create multiple MSTs even when no strict second exists. Kruskal + path scan is simple; LCA + binary lifting speeds up many queries. Always distinguish whether a disconnected graph has an MST or only an MSF.
