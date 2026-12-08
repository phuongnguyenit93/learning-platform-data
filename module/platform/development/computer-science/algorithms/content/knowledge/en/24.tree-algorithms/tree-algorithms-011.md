# Heavy-Light Decomposition (HLD) for Path Queries

**Heavy-Light Decomposition (HLD)** is a technique that turns queries along a **path between two vertices of a tree** into a small number of queries over **contiguous array segments**. Combined with a Segment Tree, HLD efficiently supports operations such as:

- Computing the **sum** or **maximum/minimum** of vertex values on path `u–v`.
- Updating a vertex's value and re-querying paths.
- Finding **LCA** (lowest common ancestor) by jumping past heavy-chain heads.
- Querying an entire **subtree** as a single contiguous segment, when HLD numbering visits heavy children first.
- Extending to **edge** weights, or updating entire paths using a lazy segment tree when the update operation is compatible.

The core lesson belongs to **Tree Algorithms**: HLD **does not compute sums or maximums by itself**; it arranges vertices into segments so a range data structure like a Segment Tree can answer the queries.

For n vertices, a standard implementation achieves:

- Tree preprocessing and HLD: **O(n)**.
- Building the Segment Tree: **O(n)**.
- Updating a single vertex: **O(log n)**.
- Path query between two vertices via Segment Tree: **O(log² n)**.
- Subtree query: **O(log n)** when numbering preserves subtree contiguity.
- Total memory: **O(n)**, since a tree has only `n−1` edges.

This lesson presents complete definitions, invariants, the segment-count bound proof, implementation steps, worked examples, **standalone Java 17+** code, and randomized testing against direct path traversal.

## 1. The Problem Solved by HLD

Given an undirected tree T with n vertices, each vertex u holds a value `a[u]`. The tree has `n−1` edges, is connected, and is acyclic.

Example:

~~~text
               1(5)
             /      \
          2(-2)     3(4)
          /   \        \
       4(7)   5(1)     6(-3)
                         /   \
                      7(6)   8(2)
~~~

Vertex labels are outside parentheses; vertex values are inside parentheses.

We want to process a sequence of operations:

- `SET 6 10`: change `a[6]` from `−3` to `10`.
- `SUM 4 7`: sum of vertex values along path `4→2→1→3→6→7`.
- `MAX 5 8`: maximum along path `5→2→1→3→6→8`.
- `SUBTREE_SUM 3`: sum of vertices in the subtree of 3 when rooted at 1.

If there is only one query and n is small, walking parent/LCA links or running BFS suffices. With **very large q**, however, traversing the whole path per query can take **O(n)**.

An n-vertex path tree has length `n−1` between its ends. Walking every vertex per query costs **O(qn)** in the worst case for q queries.

HLD decomposes every path into **O(log n) contiguous segments**, and the Segment Tree handles each segment in O(log n). Total time for q path queries is roughly **O(q log² n)** after O(n) preprocessing.

### Key Point to Remember

HLD is designed for **trees**. If the input is a general graph with cycles, “the unique path between two vertices” no longer holds. To apply HLD to a graph, you must first identify a specific **tree** or well-defined derived tree (such as a spanning tree or decomposition tree) and query that tree.

## 2. Core Arrays of a Rooted Tree

Choose a root, typically vertex 1. For each vertex u, compute:

| Array | Meaning |
| --- | --- |
| `parent[u]` | Parent of u in the rooted tree; root has no parent |
| `depth[u]` | Number of edges from root to u |
| `size[u]` | Number of vertices in u's subtree, including u |
| `heavy[u]` | A child of u with the **largest** subtree; `−1` if leaf |
| `head[u]` | Top vertex of the heavy chain containing u |
| `pos[u]` | Index in the linearized array after decomposition |
| `vertexAtPos[p]` | Vertex placed at linear index p |

Vertex v is a **child of u** if `parent[v]=u`. Subtree size:

**`size[u] = 1 + sum of size[v] over all children v of u`.**

Once all children's sizes are known, select:

**`heavy[u]` = a child v with maximum `size[v]`.**

If multiple children tie for largest size, pick one arbitrarily (e.g., smallest label for deterministic runs). Tie-breaking **does not affect HLD correctness**.

The edge from u to `heavy[u]` is called a **heavy edge**. Every edge from u to any other child is called a **light edge**.

**At most one heavy edge goes downward from any vertex**. This guarantees heavy edges form non-branching vertex chains.

## 3. Example Identifying Heavy and Light Edges

For the 8-vertex tree from the start:

~~~text
          1
         / \
        2   3
       / \   \
      4   5   6
             / \
            7   8
~~~

Subtree sizes:

| Vertex | size |
| ---: | ---: |
| 4, 5, 7, 8 | 1 |
| 2 | 3 |
| 6 | 3 |
| 3 | 4 |
| 1 | 8 |

Choosing heavy children, breaking ties by smaller label:

- `heavy[1]=3` because `size[3]=4` exceeds `size[2]=3`.
- `heavy[3]=6` because 6 is the only child.
- `heavy[6]=7` because `size[7]=size[8]=1` and 7 is smaller.
- `heavy[2]=4` because `size[4]=size[5]=1` and 4 is smaller.
- Leaves `4,5,7,8` have `heavy=−1`.

Resulting heavy chains:

~~~text
Chain A: 1 -> 3 -> 6 -> 7
Chain B: 2 -> 4
Chain C: 5
Chain D: 8
~~~

Edges `1–2`, `2–5`, and `6–8` are **light edges**.

Every vertex belongs to **exactly one heavy chain**. A chain may have length one.

**Do not confuse “heavy” with large vertex value or edge weight.** Heavy children are chosen strictly by **subtree size**, not `a[u]`, edge weights, or depth. That is what produces the O(log n) chain-jump proof.

## 4. Why Are Only O(log n) Light Edges Crossed?

Suppose v is a **light child** of u. Because `heavy[u]` is a child of maximum size:

**`size[heavy[u]] ≥ size[v]`.**

The subtrees of `heavy[u]` and v are disjoint, and u itself is distinct from both. Thus:

**`size[u] ≥ 1 + size[heavy[u]] + size[v] ≥ 1 + 2·size[v]`.**

Hence:

**`size[v] < size[u]/2`.**

Each time you step downward from u along a **light edge**, the subtree size shrinks by more than half.

A sequence of light edges along any root-to-leaf path cannot exceed **O(log₂ n)** steps, because initial size is at most n and halves on every light step.

Heavy edges can appear many times along a long path, yet **they belong to the same chain**, so they merge into **one contiguous range query** instead of being inspected edge by edge.

**Corollary:** any path `u–v` splits into **O(log n)** segments along heavy chains, typically processed as two upward climbs from u and v to their LCA.

Be precise: this bounds the **number of chains/segments**, not the number of vertices on the path. A path can have O(n) vertices while still spanning only O(log n) segments.

## 5. Numbering HLD into a Contiguous Array

After choosing heavy edges, assign positions into `base[]` so that **all vertices in each heavy chain have contiguous `pos` indices**.

A standard way is **visiting the heavy child before light children** (heavy-first DFS order). This also gives a stronger property:

**All vertices in u's subtree occupy one contiguous segment starting at `pos[u]` of length `size[u]`.**

That is:

**`subtree(u) ↔ [pos[u], pos[u]+size[u]−1]`.**

In code, we use an iterative loop and task stack instead of recursion to avoid call-stack overflow on path trees. The order still ensures every heavy chain is contiguous and every subtree forms a single block.

For the 8-vertex example, one valid ordering is:

~~~text
pos (0-based):     0   1   2   3   4   5   6   7
vertexAtPos:       1   3   6   7   8   2   4   5
base[] value:      5   4  -3   6   2  -2   7   1

Chain A: [0..3] = [1,3,6,7]
Chain D: [4..4] = [8]
Chain B: [5..6] = [2,4]
Chain C: [7..7] = [5]

subtree(3): [1..4] = [3,6,7,8]
subtree(2): [5..7] = [2,4,5]
~~~

Note that `pos` **is not depth**, and adjacent elements by `pos` need not share an edge in the tree (e.g., index 4 is vertex 8 while index 5 is vertex 2, on separate branches).

**Only intervals proved valid** — heavy chains or entire subtrees — may be used as query ranges. You cannot blindly take `[pos[u],pos[v]]` to represent path `u–v` if they do not lie on the same chain.

## 6. Segment Tree Over `base[]` Ranges

HLD decides **which ranges** in `base[]` to inspect. The Segment Tree decides **what to compute on those ranges**.

Suppose each vertex carries weight `a[u]` and we need two functions:

- `sum(l,r)`: sum of values over `[l,r]`.
- `max(l,r)`: maximum value over `[l,r]`.

Each Segment Tree node can store a pair:

**`Aggregate = (sum, max)`.**

Merging two disjoint segments:

**`combine((s₁,m₁),(s₂,m₂))=(s₁+s₂,max(m₁,m₂))`.**

Neutral (identity) element:

**`(0, −∞)`.**

With `long` in Java, `Long.MIN_VALUE` serves as the identity for maximum, provided sums and arithmetic stay within data limits. **Never use 0 as the identity for max** when values can be negative, or an all-negative path would wrongly report max 0.

The Segment Tree provides:

- Build from `base[]`: O(n).
- Update value at one `pos[u]`: O(log n).
- Query range `[l,r]`: O(log n).
- Query entire `base[]`: O(1) via root node if needed.

The Java code below uses an iterative Segment Tree with two arrays `sum[]` and `max[]`, returning an aggregate pair.

### Requirements on the Merge Operator

To answer queries by splitting into ranges and merging, the merge operation must be **associative**. Sum, min, max, and gcd are associative.

Sum and max are also **commutative**: swapping range order leaves the result unchanged, simplifying path-query code.

For **non-commutative** operations like string concatenation, matrix multiplication, or directed state composition, you must preserve **path traversal direction**; see the dedicated section on non-commutative queries.

## 7. Path Queries `u–v` by Jumping Chain Heads

Let u and v be the two queried vertices. HLD uses `head[u]` and `head[v]`.

**While `head[u] != head[v]`:**

1. Compare depths `depth[head[u]]` and `depth[head[v]]`.
2. Pick the side with the **deeper chain head**; assume that is u.
3. The segment from `head[u]` down to u lies entirely on one heavy chain, so query the Segment Tree on **`[pos[head[u]], pos[u]]`**.
4. Combine that segment into the answer.
5. Advance u to **`parent[head[u]]`** — crossing one light edge.
6. Repeat until both vertices lie on the same chain.

**When `head[u] == head[v]`:**

If `depth[u] > depth[v]`, swap u and v. Now u is an ancestor of v **on the same chain**. The final segment is:

**`[pos[u], pos[v]]`.**

Combine this final segment and return the answer.

Pseudocode for **vertex** sum/max including both endpoints u,v:

~~~text
answer = neutralAggregate

while head[u] != head[v]:
    if depth[head[u]] < depth[head[v]]:
        swap(u,v)

    answer = combine(answer,
                     segmentQuery(pos[head[u]], pos[u]))
    u = parent[head[u]]

if depth[u] > depth[v]:
    swap(u,v)

answer = combine(answer, segmentQuery(pos[u],pos[v]))
return answer
~~~

### Why Pick the Deeper Chain Head?

If u's chain head is deeper than v's chain head, the entire segment from u up to `head[u]` lies strictly below `LCA(u,v)` on u's side and contains nothing from v's side. Thus we can **consume this entire segment**, cross the light edge upward, and neither miss nor double-count any vertex.

Once both heads match, the remaining path between the two vertices lies along that single chain from the shallower vertex to the deeper one. The LCA is included **exactly once** in vertex-value queries.

### Complexity

Each `while` iteration climbs one side past its chain head via one light edge. There are O(log n) such climbs. Each Segment Tree query takes O(log n). Total:

**O(log² n).**

Because an entire heavy chain of length O(n) is handled by a single range query, path length **does not directly enter** per-query time.

## 8. Trace of Path `4–7` in the Example

Tree rooted at 1 has HLD:

~~~text
Chain A: 1--3--6--7
Chain B: 2--4
Chain C: 5
Chain D: 8
~~~

Queried path:

**`4 → 2 → 1 → 3 → 6 → 7`**

Corresponding values:

**`7, −2, 5, 4, −3, 6`.**

Sum is:

**`7−2+5+4−3+6=17`.**

Maximum is **7**.

HLD steps:

1. `head[4]=2` has depth 1, while `head[7]=1` has depth 0.
2. Take Chain B segment from 2 to 4: **`[pos[2],pos[4]]=[5,6]`**, containing `[−2,7]`, sum 5, max 7.
3. Move u from 4 to `parent[2]=1`.
4. Now `u=1`, `v=7` share `head=1`. Take Chain A segment `[pos[1],pos[7]]=[0,3]`, containing `[5,4,−3,6]`, sum 12, max 6.
5. Merge: sum **`5+12=17`**, max **`max(7,6)=7`**.

Two Segment Tree queries replaced traversing all six vertices individually.

### Path `7–8` Example

The path is `7→6→8`, with values `6,−3,2`. Sum is **5**, max is **6**.

Because 8 is its own single-vertex chain, HLD queries single-vertex segment 8 first, then the contiguous segment from 6 to 7 on Chain A.

### When Both Endpoints Are Identical

Path `u→u` contains **one vertex u** for vertex queries:

- `sum(u,u)=a[u]`.
- `max(u,u)=a[u]`.

Do not treat it as an empty segment when querying **vertex weights**.

## 9. Updating a Single Vertex

For the operation:

**`SET(u,x)`** — set the value of vertex u to x,

simply perform a point update on the Segment Tree:

**`segmentTree.set(pos[u],x)`.**

No recomputation of `size`, `heavy`, `head`, or `pos` is needed, because HLD depends only on **tree topology**, not vertex values.

In the example, after `SET(6,10)`:

- Path `4–7`: `7−2+5+4+10+6 =` **30**, max **10**.
- Path `5–8`: `1−2+5+4+10+2 =` **20**, max **10**.
- Subtree 3 has values `4,10,6,2`, sum **22**, max **10**.

Cost per `SET` is **O(log n)**.

### Point Updates vs. Whole-Path Updates

`SET(u,x)` modifies one value, needing only a point update.

`ADD_PATH(u,v,delta)` adds `delta` to **every vertex on the path**: HLD still decomposes the path into O(log n) segments, while the Segment Tree must support **range add** via lazy propagation. Each segment update then takes O(log n), totaling O(log² n).

Do not use a point-update Segment Tree to update vertices on the path one by one if you need O(log² n); that degrades to `O(length(path) log n)` in the worst case.

## 10. Subtree Queries and the Role of Heavy-First Order

With a fixed root, if `pos` is assigned by **visiting the heavy child first, then light subtrees**, the entire subtree of u occupies:

**`[pos[u], pos[u]+size[u]−1]`.**

Hence:

~~~text
subtreeQuery(u)
    = segmentQuery(pos[u],
                   pos[u]+size[u]-1)
~~~

Just **one** Segment Tree query, taking **O(log n)**.

In our example:

~~~text
subtree(3) = {3,6,7,8}
base positions = [1..4]
values before update = [4,-3,6,2]
sum = 9, max = 6
~~~

After updating `a[6]=10`, subtree 3 has sum 22 and max 10.

### Prerequisite

Not every valid HLD numbering makes subtrees contiguous. If you number **chains in an arbitrary order**, `[pos[u],pos[u]+size[u]−1]` could include vertices outside the subtree.

The code below lays down an entire heavy chain first, then processes its light subtrees using a **LIFO** stack in matching order so subtrees stay contiguous. The independent test oracle compares `subtreeQuery` directly against parent-based child traversal to catch ordering bugs.

If you need to change the **tree root per query**, the subtree of u under the new root is no longer simply this single segment; handle it via LCA and subtree complements.

## 11. LCA via HLD

The **Lowest Common Ancestor (LCA)** of u,v is their deepest common ancestor under the fixed root.

LCA can be found directly from HLD arrays:

~~~text
while head[u] != head[v]:
    if depth[head[u]] > depth[head[v]]:
        u = parent[head[u]]
    else:
        v = parent[head[v]]

return u if depth[u] < depth[v] else v
~~~

Each step jumps across one light edge on the side with the deeper chain head. Because the number of light edges from any vertex to the root is O(log n), HLD-based LCA runs in **O(log n)**.

Examples:

- `LCA(4,5)=2`.
- `LCA(4,7)=1`.
- `LCA(7,8)=6`.

### When to Use a Dedicated LCA Method?

If only LCA is needed, **binary lifting** is also standard with O(n log n) preprocessing and O(log n) per query (among other variants). When already using HLD for path queries, head-based LCA is convenient because it needs no extra jump table.

If you only need static path sums with **no updates**, root-prefix sums:

**`sumPath(u,v)=prefix[u]+prefix[v]−2·prefix[lca]+a[lca]`**

also work with LCA. Once vertex values update dynamically, HLD + Segment Tree is generally much more convenient than static prefixes.

## 12. Complete Java 17+ Code: HLD + Segment Tree

The program supports:

- `path(u,v)`: returns **sum and maximum** along path `u–v`, including both endpoints.
- `setValue(u,x)`: sets the value of a single vertex.
- `subtree(u)`: sum and maximum over u's subtree when rooted at 1.
- `lca(u,v)`: finds the lowest common ancestor.

Input is an **undirected tree** with `n≥1` vertices numbered **1..n**, exactly `n−1` edges, and a `long` value per vertex. The constructor validates the tree with DSU: self-loops, parallel edges forming cycles, or any cycle are rejected; with `n−1` edges and no cycles, connectivity is guaranteed.

To avoid **call-stack** overflow on very long path trees, the DFS order and decomposition steps run **iteratively using array stacks** without recursion.

The Segment Tree uses `Math.addExact` to **detect** `long` overflow instead of returning wrong sums. This assumes all intermediate sums fit in `long`; if a problem allows larger values/sums, switch sums to `BigInteger`. `Long.MIN_VALUE` acts as the identity for maximum, valid even when all vertex values are negative.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class HeavyLightPathQueriesDemo {

    record Aggregate(long sum, long max) {}

    static final Aggregate NEUTRAL =
            new Aggregate(0L, Long.MIN_VALUE);

    static Aggregate merge(Aggregate a, Aggregate b) {
        return new Aggregate(
                Math.addExact(a.sum(), b.sum()),
                Math.max(a.max(), b.max()));
    }

    static final class DSU {
        final int[] parent;
        final int[] size;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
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

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) return false;
            if (size[a] < size[b]) {
                int tmp = a;
                a = b;
                b = tmp;
            }
            parent[b] = a;
            size[a] += size[b];
            return true;
        }
    }

    static final class SegTree {
        final int base;
        final long[] sum;
        final long[] max;

        SegTree(long[] values) {
            int b = 1;
            while (b < values.length) {
                b <<= 1;
            }
            base = b;

            sum = new long[2 * base];
            max = new long[2 * base];
            Arrays.fill(max, Long.MIN_VALUE);

            for (int i = 0; i < values.length; i++) {
                sum[base + i] = values[i];
                max[base + i] = values[i];
            }

            for (int i = base - 1; i >= 1; i--) {
                pull(i);
            }
        }

        void pull(int i) {
            sum[i] = Math.addExact(
                    sum[i << 1], sum[i << 1 | 1]);
            max[i] = Math.max(
                    max[i << 1], max[i << 1 | 1]);
        }

        void set(int index, long value) {
            int i = base + index;
            sum[i] = value;
            max[i] = value;
            for (i >>= 1; i >= 1; i >>= 1) {
                pull(i);
            }
        }

        Aggregate query(int left, int right) {
            if (left > right) return NEUTRAL;

            int l = base + left;
            int r = base + right;
            Aggregate a = NEUTRAL;
            Aggregate b = NEUTRAL;

            while (l <= r) {
                if ((l & 1) == 1) {
                    a = merge(a,
                            new Aggregate(sum[l], max[l]));
                    l++;
                }
                if ((r & 1) == 0) {
                    b = merge(
                            new Aggregate(sum[r], max[r]), b);
                    r--;
                }
                l >>= 1;
                r >>= 1;
            }
            return merge(a, b);
        }
    }

    static final class HLD {
        final int n;
        final List<List<Integer>> adj;
        final int[] parent;
        final int[] depth;
        final int[] subtreeSize;
        final int[] heavy;
        final int[] head;
        final int[] pos;
        final int[] vertexAtPos;
        final SegTree seg;

        HLD(int n, int[][] edges, long[] values) {
            if (n < 1 || edges == null || values == null
                    || edges.length != n - 1
                    || values.length != n) {
                throw new IllegalArgumentException(
                        "Expected a tree and n vertex values");
            }
            this.n = n;
            adj = new ArrayList<>(n);
            for (int i = 0; i < n; i++) {
                adj.add(new ArrayList<>());
            }

            DSU dsu = new DSU(n);
            for (int[] e : edges) {
                if (e == null || e.length != 2
                        || e[0] < 1 || e[0] > n
                        || e[1] < 1 || e[1] > n) {
                    throw new IllegalArgumentException(
                            "Invalid edge endpoints");
                }
                int u = e[0] - 1;
                int v = e[1] - 1;
                if (!dsu.union(u, v)) {
                    throw new IllegalArgumentException(
                            "Cycle or repeated edge in tree input");
                }
                adj.get(u).add(v);
                adj.get(v).add(u);
            }

            parent = new int[n];
            depth = new int[n];
            subtreeSize = new int[n];
            heavy = new int[n];
            head = new int[n];
            pos = new int[n];
            vertexAtPos = new int[n];

            Arrays.fill(parent, -2);
            Arrays.fill(heavy, -1);

            // Iterative DFS order from root vertex 1 (index 0).
            int[] order = new int[n];
            int[] stack = new int[n];
            int top = 0;
            int count = 0;

            parent[0] = -1;
            stack[top++] = 0;

            while (top > 0) {
                int u = stack[--top];
                order[count++] = u;

                for (int v : adj.get(u)) {
                    if (v == parent[u]) continue;
                    parent[v] = u;
                    depth[v] = depth[u] + 1;
                    stack[top++] = v;
                }
            }
            if (count != n) {
                throw new IllegalArgumentException(
                        "Tree is disconnected");
            }

            // Compute subtree sizes and heaviest children bottom-up.
            for (int i = n - 1; i >= 0; i--) {
                int u = order[i];
                subtreeSize[u] = 1;

                for (int v : adj.get(u)) {
                    if (v == parent[u]) continue;

                    subtreeSize[u] += subtreeSize[v];
                    if (heavy[u] == -1
                            || subtreeSize[v] >
                               subtreeSize[heavy[u]]
                            || (subtreeSize[v] ==
                                subtreeSize[heavy[u]]
                                && v < heavy[u])) {
                        heavy[u] = v;
                    }
                }
            }

            // Assign positions. Work items are new light chains.
            // Process one heavy chain continuously; nested light
            // subtrees are handled in LIFO order.
            int[] chainNode = new int[n];
            int[] chainHead = new int[n];
            int jobs = 0;
            chainNode[jobs] = 0;
            chainHead[jobs++] = 0;
            int timer = 0;

            while (jobs > 0) {
                jobs--;
                int start = chainNode[jobs];
                int h = chainHead[jobs];

                for (int u = start; u != -1; u = heavy[u]) {
                    head[u] = h;
                    pos[u] = timer;
                    vertexAtPos[timer++] = u;

                    for (int v : adj.get(u)) {
                        if (v != parent[u] && v != heavy[u]) {
                            chainNode[jobs] = v;
                            chainHead[jobs++] = v;
                        }
                    }
                }
            }

            long[] linear = new long[n];
            for (int u = 0; u < n; u++) {
                linear[pos[u]] = values[u];
            }
            seg = new SegTree(linear);
        }

        private int index(int vertex) {
            if (vertex < 1 || vertex > n) {
                throw new IllegalArgumentException(
                        "Vertex outside 1..n");
            }
            return vertex - 1;
        }

        // Query values ON VERTICES, including both endpoints.
        Aggregate path(int vertexU, int vertexV) {
            int u = index(vertexU);
            int v = index(vertexV);
            Aggregate answer = NEUTRAL;

            while (head[u] != head[v]) {
                if (depth[head[u]] < depth[head[v]]) {
                    int tmp = u;
                    u = v;
                    v = tmp;
                }

                answer = merge(answer,
                        seg.query(pos[head[u]], pos[u]));
                u = parent[head[u]];
            }

            if (depth[u] > depth[v]) {
                int tmp = u;
                u = v;
                v = tmp;
            }

            return merge(answer, seg.query(pos[u], pos[v]));
        }

        void setValue(int vertex, long value) {
            int u = index(vertex);
            seg.set(pos[u], value);
        }

        Aggregate subtree(int vertex) {
            int u = index(vertex);
            return seg.query(
                    pos[u], pos[u] + subtreeSize[u] - 1);
        }

        int lca(int vertexU, int vertexV) {
            int u = index(vertexU);
            int v = index(vertexV);

            while (head[u] != head[v]) {
                if (depth[head[u]] > depth[head[v]]) {
                    u = parent[head[u]];
                } else {
                    v = parent[head[v]];
                }
            }
            return (depth[u] < depth[v] ? u : v) + 1;
        }
    }

    static void show(String title, Aggregate value) {
        System.out.println(title + ": sum=" + value.sum()
                + ", max=" + value.max());
    }

    public static void main(String[] args) {
        HLD h = new HLD(8,
                new int[][] {
                    {1, 2}, {1, 3},
                    {2, 4}, {2, 5},
                    {3, 6}, {6, 7}, {6, 8}
                },
                new long[] {5, -2, 4, 7, 1, -3, 6, 2});

        show("Path 4-7", h.path(4, 7));
        show("Path 5-8", h.path(5, 8));
        show("Path 7-8", h.path(7, 8));
        show("Path 3-3", h.path(3, 3));
        show("Subtree 3", h.subtree(3));

        System.out.println("LCA 4-5: " + h.lca(4, 5));
        System.out.println("LCA 4-7: " + h.lca(4, 7));
        System.out.println("LCA 7-8: " + h.lca(7, 8));

        h.setValue(6, 10);
        show("After SET6 Path 4-7", h.path(4, 7));
        show("After SET6 Path 5-8", h.path(5, 8));
        show("After SET6 Subtree 3", h.subtree(3));

        HLD neg = new HLD(3,
                new int[][] {{1, 2}, {2, 3}},
                new long[] {-8, -6, -9});
        show("All negative", neg.path(1, 3));

        HLD single = new HLD(1, new int[][] {},
                new long[] {-9});
        show("Single before", single.path(1, 1));
        single.setValue(1, 3);
        show("Single after", single.subtree(1));
    }
}
~~~

Save as **`HeavyLightPathQueriesDemo.java`** in your working directory. Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 HeavyLightPathQueriesDemo.java
java HeavyLightPathQueriesDemo
~~~

**Exact output of the example:**

~~~text
Path 4-7: sum=17, max=7
Path 5-8: sum=7, max=5
Path 7-8: sum=5, max=6
Path 3-3: sum=4, max=4
Subtree 3: sum=9, max=6
LCA 4-5: 2
LCA 4-7: 1
LCA 7-8: 6
After SET6 Path 4-7: sum=30, max=10
After SET6 Path 5-8: sum=20, max=10
After SET6 Subtree 3: sum=22, max=10
All negative: sum=-23, max=-6
Single before: sum=-9, max=-9
Single after: sum=3, max=3
~~~

### Implementation Choices to Understand

**Input graph must be a tree.** The constructor verifies `n−1` edges and uses DSU to reject cycles, self-loops, or duplicate edges causing cycles. When `n−1` edges form no cycles, the graph is connected, so parents for all n vertices can be determined from root 1.

**Two passes over the tree.** The first pass traverses with a stack to build `parent`, `depth`, and `order`. Reverse traversal of `order` computes child sizes before parent sizes and selects `heavy`. The second pass lays out chains into `base[]` in heavy-first order for both path and subtree queries.

**`head[u]` is the chain top.** When two heads differ, we query the entire segment from the deeper side's head down to the current vertex, then jump to the parent of that head.

**Segment Tree holds both sum and max.** Two separate Segment Trees are not needed; a single node stores the aggregate pair as long as `merge` is associative.

**No recursion.** A tree can be a very long path; explicit array stacks eliminate `StackOverflowError` risk from recursive DFS in Java.

**Updates do not alter the decomposition.** Changing a vertex value only updates the Segment Tree. If a problem changes **the edge topology of the tree**, static HLD cannot update in O(log n) this way; you must rebuild or use a dynamic tree structure like a link-cut tree when truly required.

## 13. Proof of Correctness for Path Queries

Two lemmas establish that HLD produces exact path results.

### Lemma 1: A Segment Within One Chain Is a Valid Array Range

A heavy chain is written contiguously from its head downward along heavy children, each step following a parent–child edge. Hence, if x and y lie on the same chain and x is an ancestor of y, the vertices on path `x→y` are precisely the indices:

**`[pos[x], pos[y]]`.**

The Segment Tree stores each vertex's value at its `pos`, so querying this range yields the exact sum/max of path `x→y`.

### Lemma 2: Each Jump Removes One Exact Segment of Path `u–v`

When `head[u]` and `head[v]` differ, pick the side with the deeper head. The segment from `head[u]` to u lies along the branch rising from u to `LCA(u,v)` and shares nothing with the remaining path on the other side.

After folding this segment's aggregate, the remaining path starts at **`parent[head[u]]`** on u's side and still ends at v. Replacing u with `parent[head[u]]` therefore omits no vertex and double-counts no vertex.

The loop terminates when both heads coincide. At that point, the remaining unvisited path is the single-chain segment from the shallower vertex to the deeper vertex.

### Theorem

By Lemma 2, the entire path `u–v` partitions into **disjoint** segments along heavy chains. By Lemma 1, each Segment Tree query returns the exact aggregate for its segment. Since merging sums and maxes is associative and commutative, combining segments in the algorithm's order yields the exact sum and maximum of the whole path.

The LCA is never counted twice because it appears only in the **final segment** when both heads match; earlier segments lie strictly below the LCA.

### Termination and Running Time

Every `while` iteration moves at least one side upward across a light edge. Any path to the root has O(log n) light edges, so there are O(log n) iterations; the final segment executes once. Each Segment Tree query takes O(log n), giving O(log² n) total time.

## 14. Queries on **Edges** Instead of Vertices

Many problems assign weights `w` to **edges** rather than `a[u]` to vertices. HLD still works by storing the weight of edge `(parent[v],v)` at **`pos[v]`**, the position of the **deeper child vertex**.

The root has no upward edge; the entry at `pos[root]` acts as an identity and **is never included** in edge-path queries.

Handling path `u–v` when heads differ:

- Query **`[pos[head[u]],pos[u]]`** on the deeper side. This includes `pos[head[u]]`, representing the edge connecting `head[u]` to **`parent[head[u]]`**. That edge belongs to the queried path because we next jump to `parent[head[u]]`.
- Move u to `parent[head[u]]`.

Once both heads match, assume u is the shallower vertex:

- **Exclude u's position** because it represents the edge from `parent[u]` to u, which lies **outside** path `u–v`.
- Query **`[pos[u]+1,pos[v]]`**.

Summary:

**vertex-path:** final segment `[pos[u],pos[v]]`.

**edge-path:** final segment **`[pos[u]+1,pos[v]]`**.

If `u=v`, the edge path has **no edges**; sum is 0 (the identity), whereas maximum needs an explicit convention (no edge exists to take max over). Never print 0 as the maximum of an empty set when negative edge weights exist.

### Subtrees When Weights Live on Edges

For the subtree of u, the edges completely inside the subtree are represented by **u's descendants**, excluding u itself. Thus the corresponding range is:

**`[pos[u]+1, pos[u]+size[u]−1]`**,

under the same heavy-first order. Do not include the edge connecting u to `parent[u]`, which lies **outside** the subtree.

### Critical Bug

Working vertex-query HLD code is off by exactly one position at the LCA if applied unchanged to edge queries. Always clarify whether each `pos` represents a **vertex value** or the **parent-to-vertex edge** before writing queries.

## 15. Non-Commutative Merges Requiring Path Direction

Sum, min, max, and gcd stay unchanged if you reverse segment order. However, some problems require:

- Concatenating characters/strings in order from u to v.
- Multiplying matrices along path order.
- Composing non-commutative functions or transitions.

In such cases, **you cannot fold every segment into a single `answer` variable in discovery order**. Segments on u's side are climbed **bottom-up**, whereas a Segment Tree typically aggregates by increasing `pos` **from chain head downward**. Reversing direction can change the result.

General solution:

1. Maintain two accumulators: **`leftPart`** for u's side and **`rightPart`** for v's side.
2. When extracting a segment on u's side, merge it in **upward direction from u** onto the end of `leftPart`.
3. When extracting a segment on v's side, merge it in **downward direction** onto the **front** of `rightPart`.
4. The Segment Tree must return both **forward** and **reverse** range aggregates (forward/reverse monoid).
5. After handling the shared-head segment, merge it in the proper direction and combine `leftPart` with `rightPart`.

The Java code in Section 12 uses **commutative sum/max**, so it needs no forward/reverse variants. Switching to string concatenation or matrix multiplication without tracking path direction will fail.

## 16. Path and Subtree Range Updates: HLD + Lazy Propagation

HLD only **splits paths into array segments**. The Segment Tree decides which updates can be performed fast.

If a problem includes:

- `ADD_PATH(u,v,delta)`: add `delta` to all vertices on the path.
- `SUM_PATH(u,v)`: query sum after updates.
- `MAX_PATH(u,v)`: query maximum after updates.

Use a **lazy segment tree supporting range add**:

Adding `delta` to a range of length `len`:

**`sum += delta·len`**,

**`max += delta`**,

and add `delta` to the lazy tag. Watch for overflow when computing `delta·len` or sums.

HLD breaks paths into O(log n) segments, and each lazy segment tree update/query takes O(log n), giving:

- Path add: **O(log² n)**.
- Path sum/max: **O(log² n)**.
- Subtree add/query: **O(log n)** because a subtree is one contiguous segment.

If the operation is **range assign (setting every element to x)**, lazy tags have different composition rules from range add. Do not share the same lazy update logic between range add and range assign without handling tag composition carefully.

### When Only Sums and Point Updates Are Needed

A Segment Tree is not mandatory. A **Fenwick Tree (BIT)** supports point updates and range sums via two prefix sums in O(log n); paired with HLD, it likewise gives O(log² n) path queries and O(log n) point updates.

However, a standard Fenwick Tree **does not support arbitrary range max with point assignments** as cleanly as a Segment Tree. When both sum and max are required, a Segment Tree is the direct choice.

## 17. Testing HLD Against a Slow Independent Solution

HLD juggles multiple arrays and index mappings, making subtle bugs easy to miss on path-shaped examples. Build a **simple oracle** for small trees:

1. For `path(u,v)`, run BFS from u in the tree to find parent chains to v; reconstruct the unique `u–v` vertices.
2. Compute sum and max directly over those vertices.
3. For `subtree(u)`, build parents rooted at 1 and traverse u's children to collect the exact subtree set.
4. For `lca(u,v)`, list u's ancestors and walk up from v until hitting the first common ancestor.
5. For `setValue(u,x)`, modify the value array directly and check subsequent queries.

Never reuse `head/pos` formulas inside the oracle, as shared HLD bugs could make both pass erroneously.

### Essential Edge Test Cases

| Case | What to Verify |
| --- | --- |
| `n=1` | `path(u,u)`, `subtree(u)`, `LCA(u,u)` all valid |
| Path tree | Long heavy chain, catches deep-stack bugs |
| Star tree | Many single-vertex chains and light edges |
| Balanced tree | Many light chains and child size ties |
| Path `u–v` through root | Does not drop or double-count LCA |
| `u=v` | Vertex path has exactly one value |
| All negative values | Maximum must not default to 0 |
| Zero values | Neutral for sum works properly |
| Multiple point updates | Segment Tree does not serve stale values |
| Subtree query on a leaf | Returns exactly one vertex |
| Subtree query on the root | Returns all n vertices |
| Edge weights instead of vertex weights | Final range excludes LCA per edge convention |
| Cyclic or self-loop input | Rejected when API requires a tree |
| Labels outside `1..n` | Explicitly rejected |

If your code prints `head[],pos[],heavy[]`, remember multiple valid HLDs can exist when child sizes tie. In QA, compare **query answers** rather than enforcing one unique numbering unless a tie-breaker is specified.

## 18. Common Mistakes

1. **Choosing `heavy` by vertex value or edge weight** rather than subtree size; breaks the O(log n) light-edge proof.
2. **Choosing more than one heavy child** for a vertex, causing chains to branch.
3. **Computing `size` top-down** before children's sizes are ready; must be bottom-up.
4. **Confusing `head[u]` with `parent[u]`**; `head` is the top of the chain, not the direct parent.
5. **Assigning `pos` without making heavy chains contiguous**, querying wrong ranges.
6. **Assuming every subtree is contiguous without heavy-first DFS order**, letting subtree queries include outside vertices.
7. **Querying `[pos[u],pos[v]]` for an arbitrary path**, even when the two vertices lie on different chains.
8. **Jumping the shallower chain head when heads differ**, complicating or breaking path splitting.
9. **Advancing u to `parent[u]` instead of `parent[head[u]]`** after querying a chain; double-counts or adds unnecessary steps.
10. **Forgetting the final segment when both heads coincide**, omitting the LCA portion.
11. **Double-counting the LCA**, especially when coding two separate upward climbs without coordinating the final range.
12. **Including the LCA's position in edge-weight queries**, adding an extra edge outside the path.
13. **Excluding the LCA's position in vertex-weight queries**, dropping one vertex's value.
14. **Initializing maximum identity to 0** when inputs can be negative.
15. **Not checking `u=v`**, skipping single-vertex paths or handling empty intervals wrongly.
16. **Rebuilding all of HLD when a vertex value changes**, when only a point update is needed.
17. **Assuming a point-update Segment Tree handles range add**, updating path vertices one by one slowly.
18. **Using a non-commutative merge without tracking path direction**, breaking string concatenation or matrix products.
19. **Mixing 1-based labels with 0-based indices**, causing array index errors.
20. **Using recursive DFS on very long path trees**, risking `StackOverflowError` in Java.
21. **Feeding cyclic or disconnected graphs into static HLD**, violating tree preconditions.
22. **Confusing HLD path queries with shortest paths in general graphs**, whereas tree paths are unique.
23. **Not guarding `long` overflow in sums**, producing wrapped positive/negative results.
24. **Using `Long.MIN_VALUE` as a “no value” sentinel for vertices**, even though it may be a valid weight; separate neutral aggregates from data.
25. **Modifying edge topology without rebuilding HLD**, leaving `parent/head/pos` stale.
26. **Testing only `u→ancestor` paths**, never testing `u,v` in separate branches.
27. **Checking only sums and ignoring max in QA**, missing neutral/merge bugs.
28. **Testing only paths and not subtrees**, missing heavy-first ordering bugs.
29. **Forgetting that changing the root alters LCA/subtrees**, even though the set of vertices on `path(u,v)` is unchanged.
30. **Enforcing one heavy assignment on tied sizes**, when multiple valid choices exist.

## 19. Self-Check Questions

**Question 1.** What problem does HLD turn into array range problems?  
**Answer:** Path and subtree queries/updates on a rooted tree, via contiguous segments of `base[]`.

**Question 2.** How is a heavy child chosen?  
**Answer:** A child with the largest `size[child]` among the current vertex's children.

**Question 3.** Why does a light child have size less than half its parent's size?  
**Answer:** The heavy child is at least as large as the light child; adding both subtrees and the parent gives `size[parent]≥1+2·size[light]`.

**Question 4.** How many heavy chains does a path cross in the worst case?  
**Answer:** O(log n) segments, because any branch to the root has O(log n) light edges.

**Question 5.** How fast is a path query with HLD + Segment Tree?  
**Answer:** O(log² n), with O(log n) per segment.

**Question 6.** How fast is a single-vertex value update?  
**Answer:** O(log n), updating only `pos[u]` in the Segment Tree.

**Question 7.** What range does u's subtree occupy under heavy-first numbering?  
**Answer:** `[pos[u], pos[u]+size[u]−1]`.

**Question 8.** When both vertices lie on the same chain, what range is queried for vertex values?  
**Answer:** `[pos[shallower vertex],pos[deeper vertex]]`, including the LCA.

**Question 9.** How does that final range differ for edge queries?  
**Answer:** Exclude the shallower vertex/LCA's slot: use `[pos[LCA]+1,pos[deeper vertex]]`.

**Question 10.** Why should the identity for max be `−∞` rather than 0?  
**Answer:** A path with all negative values must return a negative maximum; 0 would override it incorrectly.

**Question 11.** Why doesn't HLD need rebuilding when vertex values change?  
**Answer:** `heavy/head/pos` depend only on tree structure and sizes, not data values.

**Question 12.** On path `4–7` in the example before updates, what are sum and max?  
**Answer:** Sum 17, max 7.

**Question 13.** After `SET(6,10)`, what are sum and max on path `4–7`?  
**Answer:** Sum 30, max 10.

**Question 14.** Can HLD find LCA on its own?  
**Answer:** Yes, by advancing the deeper chain head upward until both share a chain, in O(log n).

**Question 15.** Can the exact same sum/max merge logic concatenate strings in `u→v` order?  
**Answer:** No; string concatenation is non-commutative, so segment directions and left/right merging order must be preserved.

**Question 16.** If edges change continuously, does static HLD update automatically?  
**Answer:** No. You must rebuild or use a dynamic tree data structure.

## 20. Summary and Implementation Checklist

A reliable HLD workflow:

1. **Validate the input is a tree** and fix a root, e.g., vertex 1.
2. Traverse the tree to compute `parent`, `depth`, and vertex order.
3. Compute **sizes bottom-up**; select a largest-subtree child as `heavy`.
4. Decompose into heavy chains, computing `head`, `pos`, and `vertexAtPos` in **heavy-first order**.
5. Populate `base[pos[u]]=a[u]`.
6. Build a Segment Tree for the required merge operation.
7. For `path(u,v)`, peel segments from the **deeper chain head** until both heads match; include the final range containing the LCA **once** for vertex queries.
8. For `point update(u,x)`, update only `pos[u]` in the Segment Tree.
9. For `subtree(u)`, query `[pos[u],pos[u]+size[u]−1]` when heavy-first order guarantees contiguity.
10. For **edge** weights, store them at the child's `pos` and **exclude the LCA slot** in the final range.
11. For **non-commutative** merges, manage left/right accumulators and forward/reverse directions separately.
12. Test on path trees, stars, balanced trees, negative values, `u=v`, repeated updates, and compare directly against BFS paths on small trees.

**Core takeaway:** HLD turns any tree path into **O(log n) array segments**. A Segment Tree processes each segment in O(log n), yielding **O(log² n)** total query time, while picking heavy children by **subtree size** is what keeps chain transitions logarithmic in n.
