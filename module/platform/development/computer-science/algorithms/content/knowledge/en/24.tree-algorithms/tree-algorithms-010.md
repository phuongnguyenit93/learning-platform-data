# Centroid Decomposition for Distance Queries

**Centroid decomposition** is a technique that partitions a **tree** into balanced parts by repeatedly choosing a **centroid** of each component, removing that centroid, and recursing on the remaining parts. The resulting structure is a **centroid tree** of height **O(log n)**, even when the original tree is a very deep path.

The power of centroid decomposition is not merely “splitting a tree”: it converts queries depending on **distances in the original tree** into a small number of operations on each vertex's **chain of centroid ancestors**. Typical tasks include toggling a vertex's marked state, asking for the **distance to the nearest marked vertex**, or asking **how many marked vertices lie within distance k**. With suitable data structures, each update or query avoids traversing the entire tree.

This lesson belongs to **Tree Algorithms**, focusing on **Centroid Decomposition for Distance Queries**. We will build centroids and the centroid tree; prove logarithmic depth; explain the path-splitting property through a separating centroid; build both dynamic query types, where **counting queries require per-branch inclusion–exclusion to avoid double counting**; provide a **standalone Java 17+ implementation** on an **unweighted** tree supporting toggling vertices; analyze time/space complexity and applicability limits; and verify against brute-force BFS.

**Learning objectives:** locate each remaining component's centroid accurately; build each vertex's centroid ancestor chain with distances in the **original tree**; update a vertex across those ancestors; answer nearest queries accurately; apply **inclusion–exclusion** for radius counting; and understand why multisets and Fenwick trees support deletions whereas a plain “min value” variable does not.

## 1. Distance Query Problem on a Tree

Given an undirected tree with **n≥1 vertices** numbered `0..n−1`, having **exactly n−1 edges**, connected and acyclic. In this lesson's implementation, **every edge has length 1**. Thus:

**`dist(u,v)` = number of edges on the unique simple path from u to v.**

Distance satisfies:

- `dist(u,u)=0`.
- `dist(u,v)=dist(v,u)`.
- Triangle inequality: `dist(u,v)≤dist(u,c)+dist(c,v)`.
- If c **lies on the simple path** between u and v, then **`dist(u,v)=dist(u,c)+dist(c,v)`**.

Each vertex v has state **active** (marked) or **inactive**. Initially, in the Java program, **all vertices are inactive**.

We want to support:

1. **`toggle(v)`:** flip the active/inactive state of v. Turning on and then off must completely undo v's contribution.
2. **`nearest(v)`:** return **`min_{u active}dist(v,u)`**; if no vertex is active, return **−1** per the API contract.
3. **`countWithin(v,k)`:** return the number of active vertices u with **`dist(v,u)≤k`**. If k is negative, return 0. If v itself is active, it counts at radius 0.

Example tree:

~~~text
       0
       |
       1 ----- 2
       |
       3 ----- 4
       |
       5 ----- 6
       |
       7
~~~

Edge list is `(0,1),(1,2),(1,3),(3,4),(3,5),(5,6),(5,7)`; the diagram simply illustrates branching at 1,3,5.

If `active={2,6}`, then `dist(4,2)=3` and `dist(4,6)=3`, so `nearest(4)=3`; `countWithin(4,2)=0` and `countWithin(4,3)=2`.

### Why Isn't Per-Query BFS Enough?

On an unweighted tree, you can run BFS from vertex v and check active status. That is completely valid, yet each query can take **O(n)** time; over q queries, cost reaches O(nq). A path tree with very large n makes repeated nearest or radius-counting queries expensive.

We need to **preprocess the static structure** of the tree so updates and queries touch only the data associated with centroids along a short ancestor chain.

## 2. What Is a Centroid of a Tree or Component?

For a connected component S of a tree containing m vertices, a vertex c is a **centroid** if after **removing c and its incident edges**, every remaining connected component has size **at most `⌊m/2⌋`**.

A centroid **differs** from a geometric center of mass and **differs** from a **tree center** defined by radius/eccentricity. Nor is it necessarily the “highest-degree vertex.”

**Example:** 7-vertex path:

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5 -- 6
~~~

Vertex 3 is the centroid: removing 3 yields two parts of sizes 3 and 3, neither exceeding half. On an 8-vertex path, either middle vertex 3 or 4 is a valid centroid; the algorithm simply picks **one** valid centroid.

### Why Does Every Tree Have a Centroid?

Start at any vertex. If removing the current vertex leaves a component with **more than half** the vertices, step to the neighbor leading into that large component. Once you cross into that side, the “outside” behind you has **fewer than half** the vertices, so you can never step back for the same reason. You cannot move forever in a finite tree, and must stop at a vertex with no part larger than `m/2` — a centroid.

You can also find a centroid using subtree sizes in a single DFS:

- Pick a temporary root in component S.
- Compute `size[v]` as the number of vertices in v's subtree (traversing only edges that do not cross already-removed centroids).
- After removing v, the “parent-side” component has size `m−size[v]`.
- Each “child-side u” component has size `size[u]`.
- v is a centroid when **`max(m−size[v], max_child size[u])≤m/2`**.

This checks **every side**, including the parent side. Picking a vertex merely because `size[v]` is close to `m/2` while ignoring the parent side can be wrong.

## 3. Building the Centroid Tree

Start with the whole tree of n vertices.

1. Pick a centroid c of the current component.
2. Record c as the root of the corresponding centroid-tree piece.
3. **Mark c as removed from subsequent centroid searches.**
4. Removing c splits the component into smaller components corresponding to c's remaining adjacent branches.
5. Recursively process each such component; the new centroid of each piece becomes a **child of c in the centroid tree**.
6. When a component has only one vertex, that vertex is its centroid and nothing remains to split.

The result is a new tree on **the same n original vertices**, whose edges connect centroid parents to centroid children and are **not necessarily original tree edges**.

### Why Is the Height O(log n)?

At each split, the centroid guarantees every remaining component has at most half as many vertices as the component before it. Along a chain from the centroid tree root down to a vertex:

**`n, ≤n/2, ≤n/4, ≤n/8, ...`.**

After O(log n) splits, the component shrinks to one vertex. Consequently:

- Each vertex has **O(log n)** centroid ancestors, including itself.
- Every update touches at most O(log n) decomposition levels.
- Total stored pairs “(original vertex v, centroid ancestor c)” is **O(n log n)**.

**Do not confuse:** the original tree can have height n if rooted at one end of a path; that does not break the O(log n) height guarantee of the **centroid tree**.

### Decomposition Applies Only When Input Is a Tree

If the graph has cycles, removing a vertex may not separate branches cleanly as in a tree; a single-parent traversal check fails to prevent revisiting. If the input is a forest, each component must be handled separately. This lesson's program requires **exactly one tree**, verifying `n−1` edges and acyclicity; together those imply connectivity.

## 4. Preprocessed Data: Centroid Ancestors and Distances

When splitting a component at centroid c, traverse **the vertices currently in that component** and store for each v:

**`Step(v,c)=(centroid=c, distance=dist_G(v,c), branch=b)`.**

Here:

- `distance` is the distance in the **original tree G**, not steps in the centroid tree.
- `branch` identifies which branch contains v **after removing centroid c**, typically taken as the **direct neighbor of c** leading into that branch.
- If `v=c`, set `distance=0` and `branch=−1` because it belongs to no child branch.

As decomposition recurses into subcomponents, each v receives additional `Step` records with deeper centroids. Thus `steps[v]` holds v's centroid ancestors from top to bottom, **at most O(log n) entries**.

### Crucial Branch Invariant

At a centroid c, the vertices of the component decomposed at c partition into:

- c itself.
- Distinct branches created by removing c.

If u and v **lie in different branches**, or one of them is c, the simple path `u↔v` in the original tree **must pass through c**, so:

**`dist(u,v)=dist(u,c)+dist(c,v)`.**

If u and v **lie in the same branch**, the path between them does not pass through c; in that case the sum through c **can exceed the true distance**.

This underlies both query types:

- **Nearest** queries can safely take the minimum over “via c” paths, because at least one centroid lies directly on the optimal pair's path.
- **Radius counting** queries cannot simply sum across all centroids, because that would **double-count** vertices or count candidates whose path via c is longer than the true distance. We must **subtract v's own branch** at each centroid.

### When Are `Step` Records Created?

Right after picking centroid c, run one DFS/BFS **within the active component**, accumulating distances from c along original edges (each of length 1). Record a `Step` for every visited vertex.

The Java code uses **explicit-stack DFS** when traversing a component. Finding the centroid also uses an explicit stack to build traversal order and subtree sizes; only the **decomposition calls themselves** use recursion, to depth O(log n). This avoids O(n)-deep recursive DFS stacks on path trees.

## 5. Querying Nearest Active Vertex

We want to support `toggle(v)` and `nearest(v)`. At each centroid c, maintain a **multiset of distances**:

**`D_c={dist(c,u) : u is active and c is a centroid ancestor of u}`.**

That is, each active vertex u contributes **one distance** to every centroid c in `steps[u]`.

### Why Use a Multiset?

Two active vertices can have the same distance to c. If you only stored `Set<Integer>`, turning off one vertex at distance d would erase d even when another active vertex at distance d remains active.

A safe implementation is **`TreeMap<Integer,Integer>`**:

- Key = distance d.
- Value = **number of active vertices** currently contributing distance d.
- On activating u: add 1 to the frequency of d at every centroid ancestor.
- On deactivating u: subtract 1; remove the key only when frequency reaches 0.
- If the map is non-empty, `firstKey()` returns the **minimum distance** to centroid c among active contributing vertices.

A single variable `best[c]=min dist(c,u)` works great when **only marking vertices** (no deletions). With **toggling**, however, turning off the vertex that set `best[c]` requires knowing the next active vertex to restore the minimum. A multiset solves that cleanly.

### Formula for `nearest`

For query vertex v, iterate over every `Step(v,c)`:

**`nearest(v)=min_c [dist(v,c)+min D_c]`**,

considering only centroids c with non-empty `D_c`. If no vertex is active anywhere, return `−1`.

Each term represents a walk from v through c to some active vertex u, which may not be the true shortest path. Yet the triangle inequality guarantees:

**`dist(v,u)≤dist(v,c)+dist(c,u)`.**

Hence no candidate through c can ever **underestimate** the true distance to u, so it cannot produce a falsely small answer. Moreover, for any pair `(v,u)`, there exists a common centroid ancestor **lying on path `v↔u`**, specifically their lowest common ancestor in the centroid tree before they were separated. At that centroid, equality holds. Therefore taking the minimum across all centroid ancestors gives the **exact** answer.

### What If v Itself Is Active?

v itself contributes distance 0 to its own `Step` at centroid v, so `nearest(v)=0`. No special case is needed as long as the query specification allows v itself as a candidate. If a problem asks for the “nearest active vertex **other than** v,” a separate structure or rule is required—do not just subtract 1 from the answer.

### Complexity with `TreeMap`

Each v has O(log n) `Step`s. Inserting/removing a frequency in `TreeMap` at each `Step` takes O(log n) worst case, so:

- `toggle(v)`: **O(log² n)**.
- `nearest(v)` in this code: at most O(log n) centroids, each `TreeMap.firstKey()` taking up to O(log n) ⇒ **O(log² n)** conservative bound.
- Maintaining a separate **cached minimum** on updates could drop query min lookup to O(log n) at the cost of deletion structure complexity. Do not claim the current `TreeMap` version is automatically O(log n) for every operation.

## 6. Counting Active Vertices Within Radius k: Branch Inclusion–Exclusion

We want:

**`countWithin(v,k)=|{u active : dist(v,u)≤k}|`.**

If at each centroid c you only counted u with `dist(u,c)≤k−dist(v,c)` and summed across all `Step(v,c)`, you would **overcount** the same u multiple times. For example, when u and v lie in the same branch of c, the true path `u↔v` does not go through c; yet u could still reside in c's data structure and also appear again at a deeper centroid.

To be exact, maintain two kinds of counters at each centroid c:

- **`All[c]`:** multiset of distances `dist(c,u)` for **all active u in the component processed when choosing c**.
- **`Sub[c][b]`:** multiset of distances `dist(c,u)` for **active u lying specifically in branch b of c** in that component.

Both `All[c]` and `Sub[c][b]` store distances from **c to u** (not from u to b). Branch `b` is identified by the **direct neighbor of c in the current component**.

### Inclusion–Exclusion Formula

For each `Step` of query vertex v with `(c,d,b)`, set:

**`remaining=k−d`.**

If `remaining<0`, nothing is counted at level c. If `remaining≥0`, add:

**`All[c].countLE(remaining)−(b=−1?0:Sub[c][b].countLE(remaining))`.**

Summing over all `Step`s:

**`countWithin(v,k)=Σ_{(c,d,b)∈steps[v]} [All_c(k−d)−Sub_{c,b}(k−d)]`**,

with `Sub_{c,−1}=0` and counters at negative thresholds equal to 0.

The condition `dist(u,c)≤k−dist(v,c)` is equivalent to `dist(v,c)+dist(c,u)≤k`. We apply it only to vertices u **not in v's branch at c**. In that case c lies on path `v↔u`, so the sum equals the **true distance**.

### Why Does Subtracting v's Branch Eliminate Duplicates?

Fix any pair `(v,u)`. Walking down from the centroid tree root:

- At every centroid c where v and u still lie in the **same branch**, u appears in `All[c]` and also in `Sub[c][branch(v,c)]`, contributing **`1−1=0`**.
- At the **first centroid that separates v and u** (or `c=v/u`), u lies in a **different** branch from v (or is c itself). It is counted **once** if the true distance is `≤k`.
- At deeper centroids along v's chain, u is already **outside** that component and never appears in `All[c]` again.

Thus each active u contributes **1 if `dist(v,u)≤k`, and 0 otherwise**. That is the exact proof of branch inclusion–exclusion.

### What Happens When k Is Very Large?

If `k≥n−1` in an unweighted tree, every vertex is at most `n−1` from v, so the answer equals the **total number of active vertices**. The formula still holds without special casing. If k is negative, `countWithin(v,k)=0`.

## 7. Supporting `countLE` with Fenwick Trees and Distance Compression

Distances in the original tree **do not change** when vertices are toggled. Therefore, during decomposition, we already know in advance:

- All possible distances that can ever enter `All[c]`.
- All possible distances that can ever enter each `Sub[c][b]`.

We can sort and **deduplicate** those distances to form a coordinate array:

`coords=[d₀<d₁<...<d_{t−1}]`.

Over this array, a **Fenwick tree (Binary Indexed Tree)** stores the current counts of each distance **among active vertices**.

### When Toggling u

For each `Step(u,c,d,b)`:

- `All[c].add(d,+1)` when turning on, `All[c].add(d,−1)` when turning off.
- If `b≠−1`, likewise `Sub[c][b].add(d,±1)`.
- Simultaneously update centroid c's `TreeMap` for `nearest`.

In each Fenwick tree, locate the exact index of d in `coords` via **binary search**, then update BIT slots stepping by `i += i&−i`.

### When Querying `countLE(t)`

Find the **upper bound** in `coords`: the first index with distance **`>t`**, which equals the count of coordinates `≤t`. Then compute the Fenwick prefix sum up to that count, stepping by `i -= i&−i`.

Distinguish carefully:

- Search for the **exact position equal to d** when updating.
- Search for the **number of coordinates `≤t`** when querying.

Even if t does not appear in `coords`, the query remains completely valid: upper bound returns how many distinct coordinates are `≤t`. If t is negative, `countLE(t)=0` since all unweighted tree distances are nonnegative.

### Why Not Use One Global Fenwick Tree for the Whole Tree?

Distances are meaningful only **relative to centroid c**. A vertex u can be at different distances from different centroid ancestors. Updating at c needs coordinates for the **component decomposed at c**, and at branch b needs its own subset. A single global Fenwick tree over n vertices cannot represent all these relative distances.

## 8. Trace on the Eight-Vertex Tree

Recall the edges:

`(0,1),(1,2),(1,3),(3,4),(3,5),(5,6),(5,7)`.

In this tree, **3 is the centroid of the entire tree**. Removing 3 leaves:

- Branch via 1 containing `{0,1,2}`, size 3.
- Branch via 4 containing `{4}`, size 1.
- Branch via 5 containing `{5,6,7}`, size 3.

Every branch has `≤4` vertices, satisfying the centroid bound for `m=8`.

Deeper centroids can pick **1** for `{0,1,2}`, **5** for `{5,6,7}`, and **4** for `{4}`. Vertices `0,2,6,7` are centroids of single-vertex components.

### Two Initial Active Vertices: 2 and 6

At centroid 3:

- `dist(3,2)=2`.
- `dist(3,6)=2`.
- Since both are active, multiset `D_3={2,2}` **retains two copies of 2** rather than collapsing them and losing multiplicity.

Query `nearest(4)`:

- `dist(4,3)=1`.
- `min D_3=2`.
- Candidate via 3 has length `1+2=3`, matching `dist(4,2)=dist(4,6)=3`.
- No active vertex is closer ⇒ answer **3**.

Query `countWithin(4,3)`:

- `Step(4,3)` has `d=1`, `branch=4`.
- `Remaining=3−1=2`.
- `All[3].countLE(2)=2` because both 2 and 6 have distance 2 to 3.
- `Sub[3][4].countLE(2)=0` because the branch via 4 has no active vertices.
- Contribution at level 3 is **2**; deeper levels do not contain 2 or 6 ⇒ answer **2**.

Query `countWithin(4,2)`:

- Remaining at `c=3` is 1.
- No active vertex in `{2,6}` has distance `≤1` to c ⇒ contribution 0.
- Answer **0**.

### Activate Vertex 5

With `active={2,5,6}`, `dist(4,5)=2`. Hence:

- `nearest(4)=2`.
- `countWithin(4,2)=1` (only 5).
- `countWithin(4,3)=3` (2,5,6).

When deactivating 6, 6's distances must be removed from **all centroid ancestors of 6**, not just its deepest centroid. Afterward, `nearest(7)=1` due to active vertex 5.

## 9. Correctness Proof of `nearest`

Let A be the set of active vertices and v the query vertex. For each centroid ancestor c of v:

`Q_c(v)=dist(v,c)+min_{u∈A∩component(c)}dist(c,u)`,

whenever that candidate set is non-empty. The algorithm returns the minimum of `Q_c`.

**No overly optimistic underestimate:** for every c and u in that set, the triangle inequality gives:

`dist(v,u)≤dist(v,c)+dist(c,u)`.

Thus no `Q_c` can be **smaller than the true shortest distance** to an active vertex. Taking the minimum over centroids can never produce a falsely small answer.

**Some candidate achieves the exact optimum:** pick an active vertex `u*` closest to v. Consider the lowest common centroid ancestor of v and `u*` in the centroid tree, denoted `c*`. Before splitting at `c*`, both lay in the same component; after removing `c*`, they lie in different branches or one of them equals `c*`. Hence `c*` lies on the **simple path** from v to `u*`:

`dist(v,u*)=dist(v,c*)+dist(c*,u*)`.

Vertex `u*` contributes to `D_{c*}`, so `min D_{c*}≤dist(c*,u*)`. Therefore:

`Q_{c*}(v)≤dist(v,c*)+dist(c*,u*)=dist(v,u*)`.

Combining both inequalities, the minimum over `Q_c` **equals `nearest(v)` exactly**.

**Note:** `Q_c` may pair v with a vertex u on the same side of c, making the walk through c longer than the true path. That never breaks **min** thanks to the triangle inequality and the existence of an exact `c*`. For **counting**, you cannot sum `Q_c` directly; branch exclusion is required.

## 10. Correctness Proof of `countWithin`

We prove every active vertex u has exactly one chance to be counted.

Consider any v,u. In the centroid tree, let `c*` be their **lowest common centroid ancestor**. For any centroid c along v's ancestor chain **strictly above `c*`**, v and u belong to the **same branch** in c's component: u's contribution is added in `All[c]` and **subtracted in `Sub[c][branch(v,c)]`**.

At `c*`, v and u lie in **different branches** (or one is `c*`), so u lies in `All` but **not** in `Sub` for v's branch. Since `c*` lies on the original tree path connecting v and u:

`dist(v,u)=dist(v,c*)+dist(c*,u)`.

Thus u is counted at `c*` **if and only if** `dist(v,u)≤k`.

At centroid ancestors of v **below `c*`**, the component no longer contains u, so u does not appear in `All`. Therefore u contributes:

- **1** if active and within radius;
- **0** if active and outside radius;
- **0** if inactive.

Summing over all u yields `countWithin(v,k)` with zero duplicates and zero omissions.

### Why Must `Sub` Store Distances from Centroid c?

We test `dist(v,c)+dist(c,u)≤k`. Therefore both `All` and `Sub` must count according to **`dist(c,u)`**, sharing the same reference vertex c. If `Sub` stored distances from the **branch root b** to u, subtracting with threshold `k−dist(v,c)` would no longer match the candidates in `All` to be excluded.

## 11. Time and Space Analysis

Let n be the number of vertices in the tree.

| Task | Time |
|---|---:|
| Validate input and build adjacency lists | O(n) |
| Find centroids and traverse components across decomposition levels | **O(n log n)** |
| Collect `Step(v,c)` and distances from centroids | **O(n log n)** |
| Sort and deduplicate coordinates for `All` and `Sub` Fenwick trees | **O(n log² n)** safe bound |
| `toggle(v)` updating Fenwick trees and `TreeMap`s | **O(log² n)** |
| `nearest(v)` across `TreeMap`s | **O(log² n)** conservative bound |
| `countWithin(v,k)` with Fenwick trees and binary search | **O(log² n)** |

**Memory:** **`O(n log n)`** for all `Step`s, coordinate arrays, and `All`/`Sub` Fenwick trees, plus O(n) for adjacency lists, validation DSU arrays, active flags, and temporary stacks. The centroid tree has n nodes and height O(log n); per-component DFS traversals use O(n) explicit stacks.

### Why Is Building Bounded by O(n log² n)?

Each vertex belongs to at most O(log n) components in the decomposition hierarchy, producing O(n log n) distance entries. However, each centroid/branch's distance list is also **sorted** to build its Fenwick tree. A centroid with m vertices incurs O(m log m) sorting cost; summing over O(log n) levels gives the safe bound **O(n log² n)**. Other compression/layout tricks can tighten build time, though you must not assign that tighter bound to Java code calling `Arrays.sort` on each list.

### Cost of Supporting Both Query Types

If you only need **`nearest`** and not **`countWithin`**, you can drop all `All`/`Sub` Fenwick trees and keep only a `TreeMap` per centroid. If you only activate vertices and **never deactivate**, a single `min[c]` value per centroid suffices, simplifying updates and memory. If you only count within radius on a static tree with no updates, cheaper preprocessing options exist.

**Not every “distance on a tree” problem needs centroid decomposition.** If queries only ask for pairwise `dist(u,v)` on a fixed tree, **LCA** preprocessing is simpler and faster. Centroid decomposition shines when **vertices have dynamic state** and queries measure distances to a **set of vertices**.

## 12. Complete Java 17+: `toggle`, `nearest`, `countWithin`

The program accepts an **unweighted tree**. All edges have length 1; distances are nonnegative and at most `n−1`, fitting in `int`. When adding two intermediate distances for a `nearest` candidate, the code uses `long` to avoid intermediate overflow before taking `min`. Whenever at least one active vertex exists, the final nearest answer is a real tree distance in `0..n−1` and can be returned as `int`.

Design:

- **`DSU`** checks that the `n−1` edges are acyclic. In an undirected graph with n vertices, `n−1` edges and acyclicity imply connectivity (a tree).
- **`findCentroid`** uses iterative DFS, `parentScan`, and `subtreeSize`; no recursion along long original-tree paths.
- **`decompose`** selects the centroid, attaches `Step(c,d,b)` to vertices in the component, and builds coordinates for `All` and each branch. Recursion occurs only on components of size `≤1/2`.
- **`Fenwick`** compresses distances by sorting, supporting `add(distance,±1)` and `countLE(radius)`.
- **`TreeMap<Integer,Integer>`** acts as the active-distance multiset at each centroid, supporting toggling.
- `steps[v]` holds v's centroids top-down; both updates and queries iterate solely over this list.

**Program contract:** `n≥1`; edge list has `n−1` entries, each with two valid distinct endpoints; the graph must be acyclic; `toggle`, `nearest`, and `countWithin` require valid v. When no vertex is active, `nearest` returns `−1` and `countWithin` returns `0`. When radius is negative, `countWithin` returns `0`. Methods use **0-based** indices, and counting **includes v itself** if active.

Save as **`CentroidDistanceDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public final class CentroidDistanceDemo {
    private static final class DSU {
        private final int[] parent;
        private final int[] size;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        private int find(int v) {
            while (parent[v] != v) {
                parent[v] = parent[parent[v]];
                v = parent[v];
            }
            return v;
        }

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]) {
                int t = a;
                a = b;
                b = t;
            }
            parent[b] = a;
            size[a] += size[b];
            return true;
        }
    }

    private static final class Step {
        final int centroid;
        final int distance;
        final int branch; // -1 iff the vertex is this centroid.

        Step(int centroid, int distance, int branch) {
            this.centroid = centroid;
            this.distance = distance;
            this.branch = branch;
        }
    }

    private static final class Walk {
        final int vertex;
        final int parent;
        final int distance;

        Walk(int vertex, int parent, int distance) {
            this.vertex = vertex;
            this.parent = parent;
            this.distance = distance;
        }
    }

    private static final class Fenwick {
        private final int[] coords;
        private final int[] bit;

        Fenwick(List<Integer> distances) {
            int[] values = new int[distances.size()];
            for (int i = 0; i < values.length; i++) {
                values[i] = distances.get(i);
            }
            Arrays.sort(values);
            int count = 0;
            for (int x : values) {
                if (count == 0 || values[count - 1] != x) {
                    values[count++] = x;
                }
            }
            coords = Arrays.copyOf(values, count);
            bit = new int[count + 1];
        }

        void add(int distance, int delta) {
            int pos = Arrays.binarySearch(coords, distance);
            if (pos < 0) {
                throw new IllegalStateException(
                        "Distance not preprocessed");
            }
            for (int i = pos + 1; i < bit.length; i += i & -i) {
                bit[i] += delta;
            }
        }

        int countLE(int radius) {
            int lo = 0;
            int hi = coords.length;
            // Upper bound: number of distinct coords <= radius.
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (coords[mid] <= radius) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            int sum = 0;
            for (int i = lo; i > 0; i -= i & -i) {
                sum += bit[i];
            }
            return sum;
        }
    }

    private static final class Solver {
        private final int n;
        private final List<Integer>[] graph;
        private final boolean[] removed;
        private final int[] parentScan;
        private final int[] subtreeSize;
        private final int[] centroidParent;
        private final List<Step>[] steps;
        private final Fenwick[] allCount;
        private final Map<Integer, Fenwick>[] branchCount;
        private final TreeMap<Integer, Integer>[] activeDistances;
        private final boolean[] active;
        private int activeCount;

        @SuppressWarnings("unchecked")
        Solver(int n, int[][] edges) {
            if (n <= 0 || edges == null || edges.length != n - 1) {
                throw new IllegalArgumentException("Invalid tree size");
            }
            this.n = n;
            graph = (List<Integer>[]) new List[n];
            steps = (List<Step>[]) new List[n];
            branchCount = (Map<Integer, Fenwick>[]) new Map[n];
            activeDistances =
                    (TreeMap<Integer, Integer>[]) new TreeMap[n];
            removed = new boolean[n];
            parentScan = new int[n];
            subtreeSize = new int[n];
            centroidParent = new int[n];
            allCount = new Fenwick[n];
            active = new boolean[n];
            activeCount = 0;

            DSU check = new DSU(n);
            for (int v = 0; v < n; v++) {
                graph[v] = new ArrayList<>();
                steps[v] = new ArrayList<>();
            }
            for (int[] edge : edges) {
                if (edge == null || edge.length != 2) {
                    throw new IllegalArgumentException("Invalid edge");
                }
                int u = edge[0], v = edge[1];
                if (u < 0 || u >= n || v < 0 || v >= n
                        || !check.union(u, v)) {
                    throw new IllegalArgumentException(
                            "Invalid tree edge or cycle");
                }
                graph[u].add(v);
                graph[v].add(u);
            }

            // n-1 valid non-cycle edges force connectedness.
            decompose(0, -1);
        }

        private int findCentroid(int start) {
            List<Integer> order = new ArrayList<>();
            ArrayDeque<Integer> stack = new ArrayDeque<>();
            parentScan[start] = -1;
            stack.push(start);

            while (!stack.isEmpty()) {
                int v = stack.pop();
                order.add(v);
                for (int u : graph[v]) {
                    if (!removed[u] && u != parentScan[v]) {
                        parentScan[u] = v;
                        stack.push(u);
                    }
                }
            }

            for (int v : order) {
                subtreeSize[v] = 1;
            }
            for (int i = order.size() - 1; i >= 0; i--) {
                int v = order.get(i);
                if (parentScan[v] != -1) {
                    subtreeSize[parentScan[v]] += subtreeSize[v];
                }
            }

            int total = order.size();
            for (int v : order) {
                int largest = total - subtreeSize[v];
                for (int u : graph[v]) {
                    if (!removed[u] && parentScan[u] == v) {
                        largest = Math.max(largest, subtreeSize[u]);
                    }
                }
                if (largest <= total / 2) {
                    return v;
                }
            }
            throw new IllegalStateException("Centroid not found");
        }

        private void decompose(int start, int parent) {
            int centroid = findCentroid(start);
            removed[centroid] = true;
            centroidParent[centroid] = parent;

            List<Integer> allDistances = new ArrayList<>();
            Map<Integer, List<Integer>> perBranch = new HashMap<>();
            allDistances.add(0);
            steps[centroid].add(new Step(centroid, 0, -1));

            // Every remaining neighbor is one distinct branch.
            for (int neighbor : graph[centroid]) {
                if (removed[neighbor]) {
                    continue;
                }
                List<Integer> branchDistances = new ArrayList<>();
                perBranch.put(neighbor, branchDistances);
                ArrayDeque<Walk> stack = new ArrayDeque<>();
                stack.push(new Walk(neighbor, centroid, 1));

                while (!stack.isEmpty()) {
                    Walk w = stack.pop();
                    steps[w.vertex].add(new Step(
                            centroid, w.distance, neighbor));
                    allDistances.add(w.distance);
                    branchDistances.add(w.distance);
                    for (int u : graph[w.vertex]) {
                        if (u != w.parent && !removed[u]) {
                            stack.push(new Walk(
                                    u, w.vertex, w.distance + 1));
                        }
                    }
                }
            }

            allCount[centroid] = new Fenwick(allDistances);
            branchCount[centroid] = new HashMap<>();
            for (Map.Entry<Integer, List<Integer>> entry
                    : perBranch.entrySet()) {
                branchCount[centroid].put(
                        entry.getKey(), new Fenwick(entry.getValue()));
            }
            activeDistances[centroid] = new TreeMap<>();

            // Recursion only on components of at most half size.
            for (int neighbor : graph[centroid]) {
                if (!removed[neighbor]) {
                    decompose(neighbor, centroid);
                }
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "Vertex out of range");
            }
        }

        void toggle(int v) {
            checkVertex(v);
            boolean turnOn = !active[v];
            int delta = turnOn ? 1 : -1;

            for (Step step : steps[v]) {
                int c = step.centroid;
                int d = step.distance;
                allCount[c].add(d, delta);
                if (step.branch != -1) {
                    branchCount[c].get(step.branch).add(d, delta);
                }

                TreeMap<Integer, Integer> bag = activeDistances[c];
                if (turnOn) {
                    bag.merge(d, 1, Integer::sum);
                } else {
                    Integer frequency = bag.get(d);
                    if (frequency == null) {
                        throw new IllegalStateException(
                                "Broken active-distance multiset");
                    }
                    if (frequency == 1) {
                        bag.remove(d);
                    } else {
                        bag.put(d, frequency - 1);
                    }
                }
            }

            active[v] = turnOn;
            activeCount += delta;
        }

        int nearest(int v) {
            checkVertex(v);
            if (activeCount == 0) {
                return -1;
            }
            long best = Long.MAX_VALUE;
            for (Step step : steps[v]) {
                TreeMap<Integer, Integer> bag =
                        activeDistances[step.centroid];
                if (!bag.isEmpty()) {
                    long candidate = (long) step.distance
                            + bag.firstKey();
                    best = Math.min(best, candidate);
                }
            }
            if (best == Long.MAX_VALUE) {
                throw new IllegalStateException("Missing active vertex");
            }
            // The true tree distance is <= n-1 and fits an int.
            return (int) best;
        }

        int countWithin(int v, int radius) {
            checkVertex(v);
            if (radius < 0) {
                return 0;
            }
            int answer = 0;
            for (Step step : steps[v]) {
                int remaining = radius - step.distance;
                if (remaining < 0) {
                    continue;
                }
                int c = step.centroid;
                answer += allCount[c].countLE(remaining);
                if (step.branch != -1) {
                    answer -= branchCount[c].get(step.branch)
                            .countLE(remaining);
                }
            }
            return answer;
        }
    }

    public static void main(String[] args) {
        Solver tree = new Solver(8, new int[][] {
            {0, 1}, {1, 2}, {1, 3}, {3, 4},
            {3, 5}, {5, 6}, {5, 7}
        });

        System.out.println("Initially nearest(4): "
                + tree.nearest(4));
        System.out.println("Initially count(4,3): "
                + tree.countWithin(4, 3));

        tree.toggle(2);
        tree.toggle(6);
        System.out.println("After activate 2,6 nearest(4): "
                + tree.nearest(4));
        System.out.println("After activate 2,6 count(4,2): "
                + tree.countWithin(4, 2));
        System.out.println("After activate 2,6 count(4,3): "
                + tree.countWithin(4, 3));
        System.out.println("After activate 2,6 nearest(7): "
                + tree.nearest(7));
        System.out.println("After activate 2,6 count(7,2): "
                + tree.countWithin(7, 2));

        tree.toggle(5);
        System.out.println("After activate 5 nearest(4): "
                + tree.nearest(4));
        System.out.println("After activate 5 count(4,2): "
                + tree.countWithin(4, 2));
        System.out.println("After activate 5 count(4,3): "
                + tree.countWithin(4, 3));

        tree.toggle(6);
        System.out.println("After deactivate 6 nearest(7): "
                + tree.nearest(7));
        System.out.println("After deactivate 6 count(7,2): "
                + tree.countWithin(7, 2));

        tree.toggle(2);
        tree.toggle(5);
        System.out.println("After clear nearest(4): "
                + tree.nearest(4));
        System.out.println("After clear count(4,4): "
                + tree.countWithin(4, 4));

        tree.toggle(1);
        System.out.println("Active itself nearest(1): "
                + tree.nearest(1));
        System.out.println("Active itself count(1,0): "
                + tree.countWithin(1, 0));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac CentroidDistanceDemo.java
java CentroidDistanceDemo
~~~

**Exact expected output:**

~~~text
Initially nearest(4): -1
Initially count(4,3): 0
After activate 2,6 nearest(4): 3
After activate 2,6 count(4,2): 0
After activate 2,6 count(4,3): 2
After activate 2,6 nearest(7): 2
After activate 2,6 count(7,2): 1
After activate 5 nearest(4): 2
After activate 5 count(4,2): 1
After activate 5 count(4,3): 3
After deactivate 6 nearest(7): 1
After deactivate 6 count(7,2): 1
After clear nearest(4): -1
After clear count(4,4): 0
Active itself nearest(1): 0
Active itself count(1,0): 1
~~~

### Why Doesn't Finding Centroids Overflow the Stack on Deep Original Trees?

`findCentroid` uses `ArrayDeque` to traverse the component, recording `parentScan` and `order`. Once the ordering is ready, it scans `order` backward to accumulate `subtreeSize` into parents. There is no recursive DFS stepping edge by edge along the tree.

When `decompose` computes distances, it also uses a stack of `Walk(vertex,parent,distance)`. Only the **recursive `decompose` calls on subcomponents after removing the centroid** recurse; each branch has size `≤m/2`, so recursion depth is O(log n).

### Why Can `parentScan` Be Reused?

Each centroid search traverses only an **unremoved connected component**, which is a tree. Every vertex in that component gets its `parentScan` overwritten during the current traversal; already-removed vertices are skipped. Because there are no cycles, checking `neighbor≠parent` suffices. Once the centroid is found, `parentScan` and `subtreeSize` are no longer needed at that level, so child `decompose` calls can reuse the arrays without corrupting data still needed at the parent level.

### Why Update Every `Step`?

Each active u contributes to every centroid ancestor c where u belonged to the component when c was selected. If you updated only u's lowest centroid, a query from a vertex v in **another branch** would never see u at their shared separating centroid.

### Why Not Build a Single Fenwick Tree for Arbitrary Vertices/Groups?

`All[c]` holds coordinates for vertices in the **initial component of centroid c**, while `Sub[c][b]` holds coordinates for **branch b** within that same component. Those sets are **static** properties of the original tree and independent of active flags; only counts inside the Fenwick trees change.

### Why Maintain Both `TreeMap` and Fenwick Trees?

`TreeMap` supports querying the **minimum** distance and removing one occurrence when toggling. `Fenwick` supports counting distances **`≤any threshold`**. A single min does not return counts, and while Fenwick can find a minimum using other techniques, keeping both clarifies the two query types and allows independent reasoning.

## 13. Edge Cases to Handle

| Case | Result / Point to Remember |
|---|---|
| `n=1`, no edges | Single centroid is vertex 0 |
| No active vertices | `nearest(v)=−1`, `countWithin(v,k)=0` |
| v itself active | `nearest(v)=0`, `countWithin(v,0)≥1` |
| `toggle(v)` twice | State reverts to original |
| Two vertices at same distance to centroid | `TreeMap` needs frequencies; do not delete whole key |
| `k<0` | `countWithin(v,k)=0` |
| `k=0` | Counts only v itself if active |
| `k≥n−1` | `countWithin(v,k)` equals total active vertices in tree |
| Path tree | Centroid depth remains O(log n) |
| Star tree | Root centroid is normally the star's center |
| Tree with two valid centroids | Picking either gives valid query results |
| Invalid vertex | API throws `IllegalArgumentException` |
| Edge list with cycle or duplicate edges forming cycle | Input rejected |
| Edge list without `n−1` edges | Input rejected |
| Very deep tree | Iterative DFS avoids recursion along original depth |
| Large-radius query | Result never exceeds total active count |
| Repeated toggling of same vertex | Frequencies never go negative if toggle logic is sound |

### Weighted-Edge Inputs

The version presented uses unit edges. For trees with **nonnegative edge weights**, the centroid decomposition idea still works, provided you:

- Store **weighted distances from c to u**, typically in `long` or a wider numeric type.
- Guard against overflow when summing weights or candidate distances.
- Coordinate-compress `long` distances in Fenwick trees and type radius k correspondingly.
- Maintain per-centroid branch structures as before.

If **negative-weight edges** exist, tree path sums are no longer a **nonnegative metric**; the triangle inequality used to prove `nearest` across centroids is no longer guaranteed when c does not lie on `u↔v`. Therefore **you must not apply the unfiltered min formula as-is** with negative weights. Different algorithms or transformations tailored to the problem may be required.

## 14. Variants to Distinguish

### 14.1. Mark-Only Vertices (No Unmarking)

If each vertex transitions `inactive→active` at most once, each centroid c can simply store:

**`best[c]=min_{u active}dist(c,u)`**.

When marking u, update `best[c]` across all centroid ancestors of u. When querying v, return the minimum `dist(v,c)+best[c]`. Each operation touches only O(log n) centroids without `TreeMap` or Fenwick trees. However, this model **does not support unmarking** properly, because the stored minimum could belong to a vertex that was turned off.

### 14.2. Sum of Distances to All Active Vertices

To compute **`sum_{u active}dist(v,u)`**, store at each centroid the **count** and **sum of distances from the centroid to active vertices**, along with the corresponding per-branch aggregates. On querying v, add **`sumDist[c]+count[c]·dist(v,c)`**, then subtract the copy for v's branch. This is the same inclusion–exclusion pattern as `countWithin`, with different stored quantities and formulas. With many active vertices, sums may need `long` or wider types.

### 14.3. Counting Active Pairs Within Distance k

If a problem asks for the number of **active vertex pairs** within distance threshold k rather than `countWithin` from a single vertex v, you can apply centroid decomposition to count pairs crossing each centroid while subtracting same-branch pairs, or pair with update structures if states change. Counting **all pairs after every toggle** is a different problem from querying **one vertex v**; analyze how to maintain the global total separately.

### 14.4. Distance Between Two Fixed Vertices u,v

If the tree is static and queries only ask for `dist(u,v)`, the standard approach is **LCA (lowest common ancestor)**. After rooting, with `depth`:

**`dist(u,v)=depth[u]+depth[v]−2·depth[LCA(u,v)]`**

for unweighted trees. Binary lifting takes O(n log n) preprocessing and O(log n) per query; faster LCA methods exist depending on needs. Centroid decomposition is unnecessary for single-pair distance queries.

### 14.5. Dynamic Edges or Changing Tree Topology

The code here allows **active states to change**, while **tree edges remain fixed**. Adding/removing edges, changing weights, or changing connectivity invalidates precomputed centroids and distances. That is a different **dynamic tree** problem, potentially requiring link-cut trees, Euler-tour trees, or rebuilding depending on the update workload.

### 14.6. Queries at Distance Exactly k

When `countWithin(v,k)` returns the active count with `dist≤k`, you can compute:

**`countExactly(v,k)=countWithin(v,k)−countWithin(v,k−1)`**,

for `k≥0`. For `k=0`, `countWithin(v,−1)=0`. If `k` is `Integer.MIN_VALUE` in Java, `k−1` overflows; handle `k<0` first, or use a wider type if a variant allows out-of-range k.

## 15. Common Mistakes

1. **Confusing centroid with eccentricity center:** the centroid criterion uses **remaining component sizes after removal**, not maximum distance.
2. **Omitting the parent side when finding a centroid:** a vertex with small child subtrees can still have a huge parent-side remainder.
3. **Not marking the centroid removed before traversing branches:** traversals can cross back through the centroid and loop infinitely.
4. **Storing distances in the centroid tree instead of the original tree:** queries need `dist_G(v,c)` in the **original tree**.
5. **Omitting the `Step` for the centroid itself:** breaks `dist=0` and `countWithin(v,0)`.
6. **Not recording which branch contains v at c:** prevents subtracting the overcounted branch.
7. **Using centroid-tree branches instead of original-tree branches at c without justification:** branches must be defined by components after removing c.
8. **Summing `All[c]` without subtracting `Sub[c][b]`:** a vertex u gets counted multiple times.
9. **Having `Sub` store `dist(u,b)` instead of `dist(u,c)`:** threshold `k−dist(v,c)` becomes inconsistent.
10. **Using a `Set` instead of a multiset for `nearest`:** removing one vertex erases a shared distance still held by another active vertex.
11. **Updating only u's nearest centroid:** fails to update shared ancestor centroids visible to v in another branch.
12. **Forgetting to undo `Sub` Fenwick trees when unmarking:** corrupts `countWithin` after toggling.
13. **Not checking `active[v]` before picking `±1`:** can drive frequencies negative.
14. **Seeing a candidate in `nearest` via c exceed the true distance and altering the formula ad hoc:** individual candidates can overestimate, yet taking the minimum over all centroids guarantees an exact candidate exists.
15. **Summing across centroids instead of taking min in `nearest`:** solves a completely different problem.
16. **Confusing `lower_bound`/`upper_bound` when counting `≤k`:** using `lower_bound` misses vertices at distance exactly k.
17. **Failing to coordinate-compress per centroid and branch:** static distance sets differ across reference points.
18. **Overflowing distances or intermediate sums in weighted variants:** pick appropriately wide numeric types.
19. **Allowing negative edges while keeping the triangle-inequality proof:** `nearest` can return wrong answers.
20. **Treating the centroid ancestor chain as a path in the original tree:** centroid tree links form a separate hierarchy.
21. **Deep recursive DFS along the original tree:** path trees can cause stack overflow.
22. **Applying tree algorithms to cyclic graphs:** parent checks cannot prevent loops and centroid invariants fail.
23. **Forgetting `n=1` or `k<0`:** indexing bugs and bogus negative answers.
24. **Ignoring Fenwick coordinate-sorting cost in build complexity:** this implementation has build bound O(n log² n), not just O(n log n).
25. **Leaving frequency 1 in `TreeMap` after deactivating a vertex:** `nearest` can return the distance to an inactive vertex.

## 16. Independent Testing with BFS

A quality test suite should compare against a **different algorithm** on small trees, rather than comparing two centroid decomposition implementations sharing the same logic.

For small unweighted trees, precompute an all-pairs distance matrix using **BFS from every vertex**:

1. From each s, run BFS on the adjacency list to compute `dist[s][v]`.
2. Maintain a simple boolean array `active[v]` across toggles.
3. After each operation, check:
   - `expectedNearest=min(dist[v][u])` over active u, or `−1` if none.
   - `expectedCount=Σ_{u active}[dist[v][u]≤k]`.
4. Compare both against `nearest` and `countWithin` from centroid decomposition.

The oracle takes O(n²) to precompute all BFS runs and O(n) per query, which is light for `n≤30` in tests and completely independent of centroid inclusion–exclusion.

### Random Testing Suggestions

To generate random trees **guaranteed connected and acyclic**, for `v=1..n−1` pick parent `p_v∈[0,v−1]` and add edge `(v,p_v)`. Include multiple shapes: stars, paths, binary trees, and skewed random trees.

Then interleave:

- Toggle a random vertex, including toggling **twice in a row**.
- Query `nearest` from a random vertex, both when none are active and when v itself is active.
- Query `countWithin` with negative radius, radius 0, near-diameter radius, and radius `>n`.
- Activate multiple vertices with the **same distance to a centroid**, then deactivate them one by one to check multiplicity handling.
- Check that `countWithin(v,k)` is **non-decreasing** in k.
- Check `0≤countWithin(v,k)≤activeCount`.
- When `activeCount>0`, `0≤nearest(v)≤n−1`.
- When `k≥n−1`, `countWithin(v,k)=activeCount`.
- When `k=0`, `countWithin(v,0)` is 1 if v is active, else 0.

### Edge Cases for Input and Correctness

| Input | Result |
|---|---|
| `n=1`, empty edges | Valid tree, one centroid |
| `n=0` | Rejected per contract |
| Missing edges, `edges.length≠n−1` | Rejected |
| Edge `u=u` | Rejected as cycle |
| Parallel edge forming cycle in `n−1` edges | Rejected |
| Endpoint negative or `≥n` | Rejected |
| Toggle out-of-range vertex | `IllegalArgumentException` |
| Query out-of-range v | `IllegalArgumentException` |
| No active vertices | `nearest=-1` and `count=0` |
| Toggle twice | Reverts to prior state, zero remaining frequency |
| Multiple active vertices at equal distance | `TreeMap` preserves multiplicity |
| Large n, deep path | No DFS recursion along original depth |

### Checking Centroid Tree Depth

You can inspect `steps[v].size()` for every v. For `n≥1`, the level count is O(log n). If it approaches n on a path tree, you are likely choosing the wrong split vertex or failing to mark centroids removed on time.

On small trees, verify **`max component size ≤ m/2`** at every decomposition step. An unbalanced decomposition can still answer queries accurately while silently losing its **logarithmic complexity guarantee**.

## 17. Checklist for Solving Distance Problems with Centroid Decomposition

- Is the input structure truly a **static tree**, not a general graph?
- Is distance measured in edge count or weight sum? Could negative edges exist?
- Is the centroid selected by component sizes **after removal**, checking the parent side too?
- Once chosen, is the centroid marked removed and do subsequent traversals ignore removed vertices?
- Does each vertex store its **centroid ancestors, original-tree distance, and branch at each centroid**?
- Is the centroid tree depth O(log n), with total `Step`s O(n log n)?
- For `nearest`, do you track multiplicities when two active vertices share the same distance to a centroid?
- Does `toggle` update **every `Step`** of the vertex and cleanly undo both `TreeMap` and Fenwick trees?
- For `countWithin`, do `All[c]` and `Sub[c][branch]` both measure **distance from centroid c**?
- When computing `countWithin`, do you add `All.countLE(k−d)−Sub.countLE(k−d)` per `Step`?
- When `branch=−1` (`v=c`), do you **skip subtracting `Sub`**?
- Does Fenwick search use **upper bound** properly for `≤`?
- Are negative k, empty active sets, `n=1`, and self-active vertices handled cleanly?
- Do all updates stay within O(log² n), and is build sorting cost accounted for?
- If queries only ask for `dist(u,v)`, would LCA be simpler?
- If edges or weights change, is it clear preprocessing must be rebuilt or replaced?
- Have you cross-checked against brute-force BFS on small trees and random toggle sequences?

**Conclusion:** centroid decomposition splits a tree into components of at most half size, creating a centroid tree of height **O(log n)**. For each vertex, it stores distances to centroid ancestors and the branch containing the vertex at each centroid. **`nearest` active** queries take the minimum over “via centroid” walks, which is exact by the triangle inequality and the existence of a common centroid on the optimal pair's path. **Radius counting** uses **`All` minus branch `Sub`** so each vertex is counted at most once, implemented with Fenwick trees over compressed distance coordinates. The Java implementation supports **`toggle`**, **`nearest`**, and **`countWithin`** in **O(log² n)** per operation after **O(n log² n)** preprocessing and **O(n log n)** memory; these guarantees assume the input is a **tree with nonnegative edge lengths**, and the demo uses unit edge lengths of 1.
