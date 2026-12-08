# LCA via Euler Tour and Range Minimum Query

**LCA** (*Lowest Common Ancestor*) of two vertices u,v in a **rooted tree** is the **deepest vertex** that is an ancestor of both u and v. The LCA problem arises when computing distances between two vertices, finding where two branches meet, answering tree queries, checking ancestry, querying paths, and designing data-structure algorithms.

A particularly useful technique reduces LCA to **RMQ** (*Range Minimum Query* — finding the minimum over an array segment) using an **Euler tour**:

1. Run DFS from the root, recording a vertex in the Euler sequence **upon entering** and **after returning from each child**.
2. Simultaneously record the **depth** corresponding to each Euler position.
3. For each vertex v, store `first[v]` as the **first occurrence index** of v in the sequence.
4. Answer `LCA(u,v)` by finding the **vertex with minimum depth** in the Euler sequence over the interval between `first[u]` and `first[v]`.

The question “where is the lowest common ancestor?” is transformed into “what is the minimum depth over an index range, and which vertex does it belong to?”. To answer RMQ quickly, we can use a **Sparse Table** (O(N log N) preprocessing, O(1) per query) or a **Segment Tree** (O(N) build, O(log N) per query). Here N is the number of vertices; the Euler sequence has length \(M=2N-1\).

This lesson covers the mathematical foundations, how to record the Euler tour properly, the proof of reduction to RMQ, both query structures, a **standalone Java 17+ program**, testing, and limitations for large trees or rerooting.

## 1. Definitions of Ancestor and LCA on a Rooted Tree

Given a connected, acyclic undirected tree of N vertices, choose a **root** r. Every non-root vertex v has a **parent** `parent[v]`, the vertex immediately before v on the path from r to v.

- **Ancestors** of v consist of v, v's parent, grandparent, ... up to r.
- By the standard convention, **every vertex is an ancestor of itself**.
- **Depth** `depth[v]` is the number of edges from r to v: `depth[r]=0`; for v≠r, `depth[v]=depth[parent[v]]+1`.
- A **common ancestor** of u and v is a vertex lying on both path r→u and path r→v.
- **LCA(u,v)** is the common ancestor with the **maximum** depth. In a rooted tree, the LCA of any pair of vertices exists and is unique.

Example:

~~~text
          0
        /   \
       1     2
      / \   / \
     3   4 5   6
    / \  | |
   7   8 9 10
~~~

Vertices are numbered 0..10, and the root is 0.

- `LCA(7,8)=3`: both 7 and 8 are children of 3.
- `LCA(7,9)=1`: the two branches through 3 and 4 meet at 1.
- `LCA(7,10)=0`: the two branches lie on opposite sides of the root.
- `LCA(5,6)=2`: both branches lie inside subtree 2.
- `LCA(9,9)=9`: a vertex is an ancestor of itself.
- `LCA(1,8)=1`: one vertex is an ancestor of the other.

**LCA depends on the root.** If you change the root, parent–child and “ancestor” relations can change, even though the undirected graph keeps the same edges. All `depth`, `first`, and Euler arrays must be interpreted **with respect to the chosen root**.

### What If the Input Is a Forest Instead of a Tree?

In a **forest** with multiple connected components, two vertices in different components **have no common ancestor** unless a super-root is defined. You can process each tree independently and return “nonexistent” when `componentId[u]!=componentId[v]`.

The Java example in this lesson accepts **a single connected tree** (N≥1, exactly N−1 undirected edges, acyclic) and **rejects** non-tree inputs; it does not silently add a super-root. Thus every valid pair of vertices has an LCA.

## 2. Which Euler Tour Is Used for LCA?

There are several “Euler tour” concepts in algorithms. The **Euler tour on a tree for finding LCA** here is neither the **Eulerian trail** visiting every edge once, nor the sequence of entry times `tin[v]` alone in DFS.

We need an **event-based vertex sequence from DFS**:

1. **Record u when first entering u**.
2. For each child v of u, traverse the entire subtree of v.
3. **Immediately after returning to u from v, record u again once**.
4. Repeat for all children.

Pseudocode:

~~~text
eulerDfs(u, parent, depth):
    first[u] = euler.size
    euler.add(u)
    eulerDepth.add(depth)

    for v in adj[u]:
        if v == parent:
            continue
        eulerDfs(v, u, depth + 1)
        euler.add(u)          // Record when returning to u.
        eulerDepth.add(depth)
~~~

**Each tree edge is traversed in both directions** during DFS (descending and returning). For N≥1 vertices, the sequence contains one initial entry for the root plus **two events per edge**:

\[
\boxed{M=2(N-1)+1=2N-1.}
\]

A leaf vertex appears only once. A vertex with k children appears k+1 times: once upon entry and once after each child.

### Euler Tour Differs from DFS Discovery Order

**Discovery** order records each vertex once, having length N. However, the **Euler sequence for LCA** must also record returns, having length \(2N-1\).

Example: a tree rooted at 0 with two children 1 and 2:

~~~text
    0
   / \
  1   2
~~~

Recording only on entry gives `[0,1,2]` with depths `[0,1,1]`. Taking the minimum on the range from 1 to 2 gives depth 1, **failing to produce LCA(1,2)=0**. The correct Euler sequence must be:

~~~text
Euler:   [0,1,0,2,0]
Depth:   [0,1,0,1,0]
first:    0 1   3
~~~

From `first[1]=1` to `first[2]=3`, the minimum depth is 0 at index 2, corresponding to vertex **0**. Recording the parent upon returning is **indispensable** in this LCA→RMQ reduction.

### Repeated Vertices in the Euler Sequence Are Normal

The Euler sequence contains multiple occurrences of the same vertex, while `first[u]` stores only its **first occurrence**. Do not replace `first[u]` with the last occurrence or store arbitrary occurrences without a clear rule. The standard reduction is proved for **first occurrence**.

**Depth at position i** is `depth[euler[i]]`; two distinct positions holding the same vertex must have the same root depth. Every consecutive step in the Euler sequence changes depth by exactly **+1** (descending one edge) or **−1** (returning up one edge), except when the sequence has only one element.

## 3. Complete Euler Tour Example on an 11-Vertex Tree

Use the tree from Section 1 with edges added in this order:

~~~text
0-1, 0-2, 1-3, 1-4, 2-5, 2-6,
3-7, 3-8, 4-9, 5-10
~~~

DFS visits neighbors **in insertion order** and skips the parent in the undirected graph. The resulting Euler sequence is:

~~~text
Index:   0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16 17 18 19 20
Vertex:  0  1  3  7  3  8  3  1  4  9  4  1  0  2  5 10  5  2  6  2  0
Depth:   0  1  2  3  2  3  2  1  2  3  2  1  0  1  2  3  2  1  2  1  0
~~~

As arrays:

~~~text
euler     = [0,1,3,7,3,8,3,1,4,9,4,1,0,2,5,10,5,2,6,2,0]
tourDepth = [0,1,2,3,2,3,2,1,2,3,2,1,0,1,2,3,2,1,2,1,0]
first     = [0,1,13,2,8,14,18,3,5,9,15]
~~~

Here `first` is indexed by **vertex ID**: `first[0]=0`, `first[1]=1`, `first[2]=13`, `first[3]=2`, etc.

### Query `LCA(7,9)`

- `first[7]=3`, `first[9]=9`.
- Euler slice from index 3 to 9: `[7,3,8,3,1,4,9]`.
- Corresponding depths: `[3,2,3,2,1,2,3]`.
- Minimum value **1** at vertex **1** ⇒ `LCA(7,9)=1`.

### Query `LCA(7,10)`

- `first[7]=3`, `first[10]=15`.
- On Euler slice `[3,15]`, DFS must return to **root 0** before moving to the subtree containing 10.
- Index 12 has `euler[12]=0`, `tourDepth[12]=0`.
- Since no depth is negative, the minimum on the range is 0 ⇒ `LCA(7,10)=0`.

### Query `LCA(9,9)`

Both endpoints `first[9]` equal **9**, so the RMQ range contains **one position**, returning vertex 9. There is no need to handle `u=v` with a separate algorithm.

### Query `LCA(1,8)`

Vertex 1 is an ancestor of 8. The range from `first[1]=1` to `first[8]=5` contains vertex 1 at the left endpoint with depth 1; DFS cannot exit subtree 1 and then discover 8 before returning to 8's region. Thus the range minimum is 1 and LCA is 1.

## 4. Why Is LCA the Minimum Depth Over an Euler Range?

Set:

\[
l=\min(first[u],first[v]),\quad r=\max(first[u],first[v]).
\]

Assume without loss of generality that `first[u] <= first[v]`, and let w be the **true LCA** of u,v.

**Observation 1.** As DFS moves from the first visit to u to the first visit to v, the active path must climb from u **up to w** (possibly u=w), and then descend along the necessary branches to v. Because u,v either lie in distinct branches below w or one is an ancestor of the other, the Euler sequence on this interval contains **at least one occurrence of w**.

**Observation 2.** Before discovering v for the first time, DFS cannot leave the entire subtree of w to climb to a strict ancestor of w and then return to that subtree: once DFS finishes subtree w and returns upward, it **never discovers** an unvisited vertex inside subtree w. Therefore, on `[l,r]`, DFS never visits a vertex with depth **less than `depth[w]`**.

Together, the two observations give:

\[
\boxed{\min_{i=l}^{r} tourDepth[i]=depth[w].}
\]

At depth `depth[w]` within that interval, the vertex appearing is **w**, because within subtree w there is only one vertex of that depth, namely w itself. Hence:

\[
\boxed{LCA(u,v)=euler[\operatorname{argmin}_{i\in[l,r]}tourDepth[i]].}
\]

**Crucial:** RMQ must not return merely the **minimum depth value**, it must return the **index achieving that minimum**, so we can map back to the vertex in `euler`. Storing only the minimum value 1 would not tell us whether the answer is vertex 1 or some other vertex of the same depth outside the range.

### What If Multiple Positions Share the Minimum Depth?

Multiple Euler positions can represent the **same LCA vertex w**, such as returning to w after two branches. Choosing the **leftmost minimum position** or the rightmost one both return the **same vertex w** in the standard LCA reduction. The program breaks ties by **leftmost position** so RMQ results are deterministic.

Never pick the vertex with the smallest ID in the range instead of the vertex with **minimum depth**; vertex IDs and ancestor levels have no mandatory mathematical relationship.

## 5. What Is the RMQ Problem?

**Range Minimum Query (RMQ)** on an array A returns the minimum element over an **index range** \([l,r]\). For LCA, array A is `tourDepth`, and we need the **index of the minimum element**.

Several structures fit:

| RMQ Approach | Preprocessing / Build | Query Time | Memory |
|---|---:|---:|---:|
| Linear scan over `[l,r]` | O(1) beyond Euler | O(M) worst case | O(1) beyond Euler |
| Sparse Table for min | **O(M log M)** | **O(1)** | **O(M log M)** |
| Segment Tree | **O(M)** | **O(log M)** | **O(M)** |
| Sqrt decomposition | O(M) | O(√M) | O(√M) |
| Specialized linear RMQ | Can be O(M) | Can be O(1) | O(M) |

Since M=2N−1, big-O bounds in terms of M and N are asymptotically equivalent.

**For a static tree with very many queries**, Sparse Table is often the practical choice: O(N log N) preprocessing and O(1) per LCA. **When memory is constrained** or you want a more general RMQ tool, Segment Tree with O(N) memory and O(log N) queries may fit better.

For **min** RMQ, results may be combined from **two overlapping intervals** in a Sparse Table because `min` is **idempotent** (\(\min(x,x)=x\)). You cannot carelessly reuse two overlapping intervals for **sum** queries, because the overlap would be counted twice.

## 6. Sparse Table: Preprocess Once, O(1) LCA

Array `euler` has length M. Define:

\[
st[k][i]=\text{Euler index with minimum tourDepth in }[i,i+2^k-1].
\]

**Initialization** for all `0<=i<M`:

\[
st[0][i]=i.
\]

**Dynamic programming:** a segment of length \(2^k\) splits into two consecutive halves of length \(2^{k-1}\):

\[
st[k][i]=
\operatorname{better}(st[k-1][i],st[k-1][i+2^{k-1}]).
\]

The helper `better(a,b)` returns the position with smaller `tourDepth`; on ties in depth, it returns the **smaller index**. This ensures deterministic output at every level.

The table is built only for i satisfying \(i+2^k\le M\), avoiding out-of-bounds array accesses.

### Query `RMQ(l,r)`

Let \(L=r-l+1\) and \(k=\lfloor\log_2 L\rfloor\). Pick two intervals of length \(2^k\):

- \([l,l+2^k-1]\)
- \([r-2^k+1,r]\)

These two intervals **cover all of \([l,r]\)** and may overlap. Return:

\[
\boxed{better(st[k][l], st[k][r-2^k+1]).}
\]

You need a `log2[len]` table or an integer-log computation per query. In Java, precomputing `log2[i]=log2[i/2]+1` for i≥2 gives O(1) lookup.

For example, the length of `[3,9]` is 7, so \(k=2\) and \(2^k=4\). The two intervals queried are `[3,6]` and `[6,9]` (overlapping at index 6), together covering 3 through 9. The minimum of the two RMQs equals the minimum of the entire range, without double-counting errors because the operator is **min**.

### Complexity

Each level k has O(M) positions, and there are O(log M) levels. Preprocessing takes **O(M log M)** time and **O(M log M)** memory. Each query uses one `log2` lookup and two table reads, taking **O(1)**.

After the O(N) Euler tour, total complexity for Q LCA queries via Sparse Table is:

\[
\boxed{O(N\log N+Q)\text{ time},\qquad O(N\log N)\text{ memory}.}
\]

This standard Sparse Table targets **static arrays**. If the tree changes edges or changes root without recomputing the Euler tour, `first` and the depth sequence are no longer valid; queries on the updated tree will be wrong.

## 7. Segment Tree: O(N) Build, O(log N) per LCA

A **Segment Tree** stores the minimum-depth Euler index for each Euler interval in a binary tree. Leaves correspond to **Euler positions**. Each internal node holds the better index of its two children.

You can implement a recursive segment tree or use an **iterative tree padded to a power-of-2 leaf size**. Let `base` be the smallest power of 2 ≥M:

- `seg[base+i]=i` for valid Euler positions i.
- Unused trailing leaves are set to `-1` (empty).
- For internal nodes i from `base-1` down to 1: `seg[i]=better(seg[2*i],seg[2*i+1])`.
- `better` ignores `-1`.

To query RMQ on `[l,r]`, shift to leaf indices `l+=base`, `r+=base`. In each iteration:

1. If l is a **right** child, fold `seg[l]` into the result and increment l.
2. If r is a **left** child, fold `seg[r]` into the result and decrement r.
3. Move both bounds up to their parents by dividing by 2.

There are at most O(log M) iterations, each doing O(1) comparisons. Hence:

\[
\boxed{O(M)\text{ build},\quad O(\log M)\text{ per RMQ},\quad O(M)\text{ memory}.}
\]

For LCA, simply take `l=min(first[u],first[v])`, `r=max(...)`, query the segment tree, and map the returned Euler index back to the vertex.

**Segment Tree does not alter the correctness of the LCA→RMQ reduction.** Bugs typically stem from how the Euler tour, `first` array, or depth comparison is built, rather than choosing Sparse Table versus Segment Tree.

### Should You Update RMQ Values If the Tree Changes?

Segment Trees normally support updating a single cell. In LCA, however, the **Euler tour depends on the tree's shape**. If you **add/remove an edge or change the root**, you cannot merely update one or two depth cells while keeping the old Euler array; many positions and ancestor relationships change.

Hence the sample code handles **static trees**. **Dynamic LCA** (continuous edge insertions/deletions and rerooting) requires different techniques or rebuilding as needed; never call Segment Tree a dynamic LCA solution just because it supports point updates.

## 8. Java 17+: Building Euler Tour, Sparse Table, and Segment Tree

The program **`EulerLcaRmqDemo.java`** compiles and runs directly. It uses **iterative DFS with stack frames** to build the Euler tour, avoiding `StackOverflowError` from deep recursion, and then constructs both RMQ structures.

**Input contract:**

- N≥1, vertex IDs `0..N-1`.
- Edge list contains exactly **N−1 undirected edges**; the program rejects self-loops, duplicate edges forming cycles, and non-tree inputs.
- Root must be a valid ID.
- Adjacency lists preserve the **order of edges passed in**, since DFS order determines the concrete Euler sequence.
- Queries `lcaSparse(u,v)` and `lcaSegment(u,v)` return the same LCA.
- `distance(u,v)` returns the edge count on the unique path between two vertices using depths.
- To make the logic clear, `int[] euler` and `int[] tourDepth` have length exactly \(2N-1\).

**Complete Java 17 code:**

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class EulerLcaRmqDemo {
    static final class DisjointSet {
        final int[] parent;
        final int[] size;

        DisjointSet(int n) {
            parent = new int[n];
            size = new int[n];
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int u) {
            while (parent[u] != u) {
                parent[u] = parent[parent[u]];
                u = parent[u];
            }
            return u;
        }

        boolean unite(int u, int v) {
            u = find(u);
            v = find(v);
            if (u == v) {
                return false;
            }
            if (size[u] < size[v]) {
                int tmp = u;
                u = v;
                v = tmp;
            }
            parent[v] = u;
            size[u] += size[v];
            return true;
        }
    }

    static List<List<Integer>> buildTree(int n, int[][] edges) {
        Objects.requireNonNull(edges, "edges");
        if (n < 1 || edges.length != n - 1) {
            throw new IllegalArgumentException(
                "tree needs n>=1 and n-1 edges"
            );
        }

        List<List<Integer>> graph = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            graph.add(new ArrayList<>());
        }

        DisjointSet dsu = new DisjointSet(n);
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2
                    || edge[0] < 0 || edge[0] >= n
                    || edge[1] < 0 || edge[1] >= n
                    || edge[0] == edge[1]) {
                throw new IllegalArgumentException("invalid tree edge");
            }
            int u = edge[0];
            int v = edge[1];
            if (!dsu.unite(u, v)) {
                throw new IllegalArgumentException(
                    "input contains a cycle"
                );
            }
            graph.get(u).add(v);
            graph.get(v).add(u);
        }
        // n-1 successful unions imply exactly one component.
        return graph;
    }

    static final class Frame {
        final int vertex;
        final int parent;
        int nextNeighbor;

        Frame(int vertex, int parent) {
            this.vertex = vertex;
            this.parent = parent;
        }
    }

    static final class Solver {
        final int n;
        final int root;
        final List<List<Integer>> graph;
        final int[] first;
        final int[] depth;
        final int[] euler;
        final int[] tourDepth;
        final int[] logs;
        final int[][] sparse;
        final int base;
        final int[] segment;
        int tourSize = 0;

        Solver(int n, int[][] edges, int root) {
            // Also prevents overflow in 2*n-1 and segment sizing.
            if (n < 1 || n > 100_000_000) {
                throw new IllegalArgumentException("unsupported n");
            }
            if (root < 0 || root >= n) {
                throw new IllegalArgumentException("invalid root");
            }

            this.n = n;
            this.root = root;
            this.graph = buildTree(n, edges);
            this.first = new int[n];
            this.depth = new int[n];
            Arrays.fill(first, -1);

            int m = 2 * n - 1;
            euler = new int[m];
            tourDepth = new int[m];
            makeEulerTour();
            if (tourSize != m) {
                throw new IllegalStateException("wrong Euler length");
            }

            logs = new int[m + 1];
            for (int i = 2; i <= m; i++) {
                logs[i] = logs[i / 2] + 1;
            }

            int levels = logs[m] + 1;
            sparse = new int[levels][];
            sparse[0] = new int[m];
            for (int i = 0; i < m; i++) {
                sparse[0][i] = i;
            }
            for (int k = 1; k < levels; k++) {
                int half = 1 << (k - 1);
                int width = 1 << k;
                sparse[k] = new int[m - width + 1];
                for (int i = 0; i + width <= m; i++) {
                    sparse[k][i] = better(
                        sparse[k - 1][i],
                        sparse[k - 1][i + half]
                    );
                }
            }

            // Iterative segment tree: leaves represent Euler positions.
            int p = 1;
            while (p < m) {
                p *= 2;
            }
            base = p;
            segment = new int[2 * base];
            Arrays.fill(segment, -1);
            for (int i = 0; i < m; i++) {
                segment[base + i] = i;
            }
            for (int i = base - 1; i >= 1; i--) {
                segment[i] = better(segment[2 * i],
                                    segment[2 * i + 1]);
            }
        }

        private void append(int u) {
            euler[tourSize] = u;
            tourDepth[tourSize] = depth[u];
            tourSize++;
        }

        // Each active frame remembers the next neighbor to inspect.
        // On returning from a child, append its parent again.
        private void makeEulerTour() {
            ArrayDeque<Frame> stack = new ArrayDeque<>();
            depth[root] = 0;
            first[root] = 0;
            append(root);
            stack.push(new Frame(root, -1));

            while (!stack.isEmpty()) {
                Frame f = stack.peek();
                List<Integer> neighbors = graph.get(f.vertex);

                if (f.nextNeighbor == neighbors.size()) {
                    stack.pop();
                    if (!stack.isEmpty()) {
                        append(stack.peek().vertex);
                    }
                    continue;
                }

                int v = neighbors.get(f.nextNeighbor++);
                if (v == f.parent) {
                    continue;
                }
                if (first[v] != -1) {
                    throw new IllegalStateException(
                        "cycle while making Euler tour"
                    );
                }

                depth[v] = depth[f.vertex] + 1;
                first[v] = tourSize;
                append(v);
                stack.push(new Frame(v, f.vertex));
            }
        }

        // Compare EULER POSITIONS by depth, then leftmost position.
        private int better(int a, int b) {
            if (a == -1) {
                return b;
            }
            if (b == -1) {
                return a;
            }
            if (tourDepth[a] != tourDepth[b]) {
                return tourDepth[a] < tourDepth[b] ? a : b;
            }
            return Math.min(a, b);
        }

        private void checkVertex(int u) {
            if (u < 0 || u >= n) {
                throw new IllegalArgumentException("invalid vertex");
            }
        }

        // Return the EULER POSITION of minimum depth on [left,right].
        private int rmqSparse(int left, int right) {
            int k = logs[right - left + 1];
            int a = sparse[k][left];
            int b = sparse[k][right - (1 << k) + 1];
            return better(a, b);
        }

        private int rmqSegment(int left, int right) {
            left += base;
            right += base;
            int result = -1;

            while (left <= right) {
                if ((left & 1) == 1) {
                    result = better(result, segment[left++]);
                }
                if ((right & 1) == 0) {
                    result = better(result, segment[right--]);
                }
                left /= 2;
                right /= 2;
            }
            return result;
        }

        int lcaSparse(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            int left = Math.min(first[u], first[v]);
            int right = Math.max(first[u], first[v]);
            return euler[rmqSparse(left, right)];
        }

        int lcaSegment(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            int left = Math.min(first[u], first[v]);
            int right = Math.max(first[u], first[v]);
            return euler[rmqSegment(left, right)];
        }

        long distance(int u, int v) {
            int ancestor = lcaSparse(u, v);
            return (long) depth[u] + depth[v]
                - 2L * depth[ancestor];
        }
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3}, {1, 4},
            {2, 5}, {2, 6}, {3, 7}, {3, 8},
            {4, 9}, {5, 10}
        };
        Solver solver = new Solver(11, edges, 0);

        System.out.println("Euler: "
            + Arrays.toString(solver.euler));
        System.out.println("Euler depths: "
            + Arrays.toString(solver.tourDepth));
        System.out.println("First: "
            + Arrays.toString(solver.first));

        int[][] queries = {
            {7, 8}, {7, 9}, {7, 10}, {5, 6},
            {9, 9}, {1, 8}, {0, 10}
        };
        for (int[] query : queries) {
            int u = query[0];
            int v = query[1];
            System.out.println("LCA(" + u + "," + v + "): "
                + solver.lcaSparse(u, v)
                + " / " + solver.lcaSegment(u, v));
        }

        System.out.println("Distance(7,9): "
            + solver.distance(7, 9));
        System.out.println("Distance(7,10): "
            + solver.distance(7, 10));

        Solver single = new Solver(1, new int[][] {}, 0);
        System.out.println("Single node LCA: "
            + single.lcaSparse(0, 0));

        try {
            new Solver(3, new int[][] {
                {0, 1}, {1, 0}
            }, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("Cycle rejected: "
                + ex.getMessage());
        }

        try {
            solver.lcaSparse(-1, 10);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid vertex rejected: "
                + ex.getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac EulerLcaRmqDemo.java
java EulerLcaRmqDemo
~~~

**Exact stdout for the example above:**

~~~text
Euler: [0, 1, 3, 7, 3, 8, 3, 1, 4, 9, 4, 1, 0, 2, 5, 10, 5, 2, 6, 2, 0]
Euler depths: [0, 1, 2, 3, 2, 3, 2, 1, 2, 3, 2, 1, 0, 1, 2, 3, 2, 1, 2, 1, 0]
First: [0, 1, 13, 2, 8, 14, 18, 3, 5, 9, 15]
LCA(7,8): 3 / 3
LCA(7,9): 1 / 1
LCA(7,10): 0 / 0
LCA(5,6): 2 / 2
LCA(9,9): 9 / 9
LCA(1,8): 1 / 1
LCA(0,10): 0 / 0
Distance(7,9): 4
Distance(7,10): 6
Single node LCA: 0
Cycle rejected: input contains a cycle
Invalid vertex rejected: invalid vertex
~~~

### Why Use Iterative DFS with Frames?

The recursive Euler pseudocode in Section 2 is easy to read, but a path tree of length N vertices has **DFS depth N**, risking `StackOverflowError` on the JVM. The Java implementation uses `Frame(vertex,parent,nextNeighbor)` to simulate it accurately:

- When first entering v: record `first[v]`, `depth[v]`, append v, and push `frame(v)`.
- While neighbors remain: inspect them sequentially in adjacency-list order.
- When no neighbors remain: pop `frame(v)`, and if a parent frame remains on the stack, **append the parent vertex** as a return event.
- When the stack is empty: DFS is complete.

This guarantees the exact length \(2N-1\) without relying on Java call-stack depth.

### Why Validate That the Input Is a Tree?

If a graph has cycles, a “descend and return along parent edges” DFS could still build a **DFS tree**, but the LCA of vertices in a cyclic graph **is not defined via unique rooted-tree ancestry**. You cannot take LCA on an arbitrary DFS tree and treat it as a unique ancestry relation of the general graph.

`buildTree` uses DSU (*Disjoint Set Union*) to reject cycles as edges are added, including duplicate edges and self-loops, while also requiring exactly N−1 edges. With N−1 edges and **no cycles**, an undirected graph is guaranteed connected and thus a tree. The code does not accept forests or directed graphs as valid trees.

### Why Do Both Sparse Table and Segment Tree Return the Same Result?

Both structures store the **Euler position index achieving minimum depth**, rather than vertex IDs or depth values. Every comparison uses the shared `better` function; when depths tie, it picks the **smaller Euler index**.

Each query normalizes the interval:

~~~text
left  = min(first[u], first[v])
right = max(first[u], first[v])
~~~

For a fixed interval, both RMQs pick the minimum-depth position in the same `tourDepth` array, yielding the same `euler[index]`. This correctness was proved for LCA in Section 4.

### Note on Large Input Sizes

The program builds **both a Sparse Table and a Segment Tree** for demonstration and cross-checking, consuming O(N log N) total memory. If production code needs only O(1) LCA, drop the segment tree. If it wants O(log N) LCA with less memory, drop the sparse table.

The solver enforces `n<=100_000_000` to avoid immediate integer overflow in `2*n-1` and segment sizing; this is **not a guarantee** that a machine can allocate all arrays near that bound. In practice, choose maximum N based on available RAM, Java array limits, and preprocessing budget. In particular, for the power-of-2 segment tree, account for `2*base` before allocating, or choose another layout for huge inputs.

## 9. Distance Formula on a Tree

For an **unweighted** tree (each edge has length 1), the path from u to v goes **up from u to LCA** and then **down from LCA to v**. Letting `w=LCA(u,v)`:

\[
\boxed{dist(u,v)=depth[u]+depth[v]-2\,depth[w].}
\]

Examples:

- `dist(7,9)=3+3-2*1=4`.
- `dist(7,10)=3+3-2*0=6`.
- `dist(7,8)=3+3-2*2=2`.
- `dist(9,9)=0`.

With O(1) LCA, edge-count distance queries also run in O(1) after preprocessing.

### Weighted Trees

LCA **does not depend on edge weights**: it depends only on tree shape and root. If each edge has a length (which can be negative if the problem only asks for the sum on the **unique** path in the tree), precompute:

\[
rootSum[v]=\sum_{\text{edges on path }r\leadsto v}w(e).
\]

Then:

\[
\boxed{pathSum(u,v)=rootSum[u]+rootSum[v]-2\,rootSum[LCA(u,v)].}
\]

If weights represent geometric lengths that must be nonnegative, that is a **data-model constraint**, not a requirement for the unique-path sum formula to hold on a tree. Use a sufficiently wide numeric type, such as `long` with overflow checks, when weights are large.

### Another Application: Ancestor Relationship Checks

`u` is an ancestor of `v` under the chosen root if and only if `LCA(u,v)==u`. After Sparse Table preprocessing, this check runs in O(1).

If you have many ancestor checks without needing general LCA, DFS `tin/tout` can also test ancestry in O(1) with only O(N) preprocessing. Do not deploy an entire Sparse Table when a simpler tool already satisfies the contract.

## 10. How to Choose Between Sparse Table and Segment Tree

| Requirement | Euler-RMQ Sparse Table | Euler-RMQ Segment Tree |
|---|---|---|
| Static tree, very many LCA queries | **Ideal**: O(1) per query | O(log N) per query |
| Limited RAM | O(N log N) is larger | **O(N)** for RMQ |
| Need independent single-cell RMQ update | Must rebuild affected tables | Supports O(log N) point update |
| Easy explanation via \(2^k\) intervals | Suitable | Suitable via binary interval splitting |
| Tree changes edges or root | Must recompute Euler | **Must also recompute Euler**, not just update a leaf |
| Cross-checking in educational demos | Can compare against range scan | Can compare against Sparse Table |

There is also **Binary Lifting**, which does not need an Euler-RMQ sequence: it precomputes \(up[k][v]\) as the \(2^k\)-th ancestor of v, equalizes depths, and lifts simultaneously. It typically takes O(N log N) preprocessing and O(log N) per query, and is especially useful when you also need **k-th ancestor**, climbing k steps, or ancestry checks.

Do not claim Binary Lifting and Euler-RMQ are **the same structure**: they solve LCA via different mechanisms and offer different query trade-offs. Which one fits best depends on vertex count, query count, and other required operations.

### Is There O(1) LCA with O(N) Preprocessing?

There exist specialized RMQ structures and theoretically optimal LCA algorithms (such as techniques based on **±1 RMQ** over the Euler depth array and block decomposition). They achieve O(N) preprocessing and O(1) queries, at the cost of more complex implementation than a Sparse Table.

A special property of this Euler sequence is that **depths of adjacent positions differ by exactly 1** in a tree. General RMQ does not exploit that structure automatically. For most practical Java problems of moderate size, an O(N log N) Sparse Table is easy to prove and reliable.

## 11. Mistakes That Completely Break Euler-Based LCA

### 11.1. Recording Each Vertex Only Once

If you use DFS preorder of length N instead of the Euler sequence of length `2N−1`, the range between two vertices in separate branches might not contain their common ancestor. For instance, `[0,1,2]` on a two-leaf tree returns the wrong `LCA(1,2)`.

**Fix:** after each child DFS finishes, record the parent vertex again **once**.

### 11.2. Recording the Wrong `first` Occurrence

`first[v]` must be set the very first time v is appended to `euler`. If you overwrite `first[v]=euler.size()` on every visit, it becomes the **last** occurrence, and the standard reduction proof breaks. The code sets `first` when first pushing `frame(v)`.

### 11.3. Taking Min by Vertex ID Instead of Depth

An Euler array holds vertex IDs like `7,3,8,1,4,9`. The minimum ID in a slice might happen to match the LCA in a toy example, but has no general guarantee. **LCA is the ancestor with minimum depth**, not the lowest vertex ID.

Store Euler indices and compare `tourDepth[index]`; only after RMQ finishes do you return `euler[index]`.

### 11.4. Forgetting to Normalize Left–Right Bounds

When `first[u] > first[v]`, swap into `left=min(...)`, `right=max(...)`. Never pass a range with `left > right` expecting RMQ to handle it backward.

### 11.5. Wrong Tie-Breaking Rule

If two positions share the minimum depth, returning either minimum position gives the same minimum depth. In code, compare **depth first, index second** so Sparse Table and Segment Tree stay consistent. Avoid breaking ties via subtraction that can overflow, or by arbitrarily preferring vertex IDs.

### 11.6. Using Sparse Table's Two-Overlapping-Range Trick for Sum

Min RMQ is idempotent, so taking `min` over two overlapping ranges is valid. Replacing `min` with `sum` double-counts the intersection. The O(1) overlapping-interval query does **not** carry over directly to sums.

### 11.7. Confusing the LCA Euler Sequence with `tin/tout`

Entry/exit times `tin[u]` and `tout[u]` are great for ancestor checks. However, an array storing only `tin` for each vertex is **not equivalent** to the Euler sequence recording upward returns used by this RMQ.

Likewise, do not confuse LCA Euler tour with finding an Eulerian circuit/trail that traverses every edge of a general graph once. The name “Euler” appears in multiple contexts.

### 11.8. Applying Directly to Graphs with Cycles

LCA has no unique tree-root ancestor meaning if the input has cycles and no spanning tree is specified. DFS produces one DFS tree, which is not a canonical rooted tree of the input. Always validate that the input is a tree.

### 11.9. Neglecting the Root and `u=v` Cases

For `u=v`, LCA is u. For `u=root`, `LCA(root,v)=root`. For a single-vertex tree, the Euler sequence has length 1, and both Sparse Table and Segment Tree must still work.

### 11.10. Treating Weighted Distance as Depth

`depth[u]` in Euler LCA is the **edge count from the root**, not total edge weight. Even with positive/negative edge weights, compare **edge-count depth** for ancestry. Store path weight sums separately in `rootSum`.

### 11.11. Mishandling Parent Back-Edges in Undirected Graphs

When scanning u's adjacency list, `u→parent[u]` returns to the parent and is **not a new child**. Forgetting to skip it causes infinite DFS loops or invalid Euler sequences. The Java implementation validates the tree and skips `v==f.parent`.

### 11.12. Miscounting Euler Sequence Length

For N vertices, the sequence must have **2N−1** entries when recording on entry and after every child. Length N means returns were omitted; length 2N means an extra root entry was likely appended by mistake, shifting `first`. A good automated check is verifying Euler length and checking `|tourDepth[i+1]-tourDepth[i]|==1` for all consecutive pairs.

## 12. Program Correctness and Invariants

The proof splits into three layers.

**Layer 1 – Correct Euler traversal.** DSU verifies the edges form a tree; DFS from `root` enters each vertex once across a parent–child edge. After each child finishes, the parent frame appends the parent again. Since the tree has N−1 edges, the sequence has `2N−1` entries, `first[v]` is the first occurrence index, and `depth[v]` equals the edge count from `root` to v.

**Layer 2 – Correct LCA-to-RMQ reduction.** By the proof in Section 4, on `[min(first[u],first[v]),max(...)]`, the minimum depth equals `depth[LCA]`, and any minimum-depth position holds the LCA vertex.

**Layer 3 – Correct RMQ structures.** Sparse Table stores the min-depth index for all intervals of length \(2^k\) by induction from two halves. A query takes the min of two intervals covering `[l,r]`, returning the overall min-depth index. Segment Tree stores the better of two children at each node; the query loop combines disjoint segments covering `[l,r]`, also returning the overall min-depth index. Both map via `euler[index]` to the true LCA.

Hence `lcaSparse(u,v)` and `lcaSegment(u,v)` both return the **lowest common ancestor** of u,v in the input tree.

### Concrete Verification Invariants

For the N=11 example:

- M=21.
- `first[v]` lies in `[0,20]`, and `euler[first[v]]==v`.
- `tourDepth[i]==depth[euler[i]]` for all i.
- `abs(tourDepth[i+1]-tourDepth[i])==1` for every adjacent pair.
- `LCA(u,u)==u` for all u.
- `LCA(root,u)==root` for all u.
- Symmetry: `LCA(u,v)==LCA(v,u)`.
- Sparse Table and Segment Tree agree for **every pair** u,v.
- Results match a slow parent-climbing LCA oracle on small trees.

A slow oracle can find LCA by lifting the deeper vertex to equal depth and then stepping both parents simultaneously until they meet. Each query takes O(tree height), which suffices to verify small datasets independently of Euler-RMQ.

## 13. Overall Complexity Analysis

With N vertices and Q queries:

**Traversal and Euler construction:** a tree has N−1 edges, adjacency lists store O(N) entries, and DFS traverses each edge twice. Euler length is `M=2N−1=O(N)`. Time O(N), space O(N).

**Sparse Table preprocessing:** `O(M log M) = O(N log N)` time and memory.

**LCA via Sparse Table:** each query uses two `first` lookups, one `log2` lookup, two table reads, and one depth comparison: **O(1)**.

**Segment Tree preprocessing:** `O(M) = O(N)` time and memory.

**LCA via Segment Tree:** `O(log M) = O(log N)`.

Summary table:

| Approach | Time for Q Queries | Main Auxiliary Memory |
|---|---:|---:|
| Euler + direct min scan | O(N+QN) | O(N) |
| Euler + Sparse Table | **O(N log N+Q)** | **O(N log N)** |
| Euler + Segment Tree | **O(N+Q log N)** | **O(N)** |
| Euler + both as in demo | O(N log N+Q) using sparse; O(log N) per segment cross-check | O(N log N) |
| Binary lifting (for comparison) | O(N log N+Q log N) | O(N log N) |

If there are **very few queries**, building large tables may not pay off. If there are **very many queries** on a static tree, Sparse Table saves significant query time.

RAM limits also matter: Sparse Table stores roughly \(M\log_2 M\) integers, whereas Segment Tree is linear in M. For very large N, an O(N log N) approach can consume substantial memory even when runtime is acceptable.

## 14. Edge Cases and How to Handle Them

| Input / Question | Correct Result |
|---|---|
| Single-vertex tree (N=1) | `Euler=[root]`, `first[root]=0`, `LCA(root,root)=root` |
| Two vertices, one edge | `Euler=[root,child,root]`, `LCA(root,child)=root` |
| Long path tree | Euler has length `2N−1`; LCA is the vertex closer to root along the path |
| Star tree | LCA of any two distinct leaves is the center root |
| `u=v` | `LCA=u` |
| `u=root` or `v=root` | `LCA=root` |
| `u/v` outside ID range | Throw error; never index RMQ out of bounds |
| Two branches of equal depth | Still pick minimum depth over the Euler range |
| Duplicate edge in input | If it creates a cycle, reject instead of treating as two valid tree edges |
| Self-loop | Not a valid tree edge; reject |
| N-vertex graph with N−1 edges and a cycle | Another vertex is disconnected; rejected via DSU |
| Disconnected graph | No single rooted tree contains all vertices; reject or process forest separately |
| Root changes after preprocessing | Must re-preprocess or use a dedicated rerooting formula |
| Weighted tree | Structural LCA is unchanged; use `rootSum` for path weight sums |
| N=0 | No root exists; the demo API rejects it |
| Large query count | Prefer one-time Sparse Table preprocessing |
| Very large tree, tight RAM | Consider Segment Tree or specialized linear RMQ |

### What If Queries Change the Root?

Suppose you preprocessed for a fixed root `r0`, and a query asks for LCA under another root r. Do not just mutate a `root` field and reuse the old `first` array.

On a fixed tree, there is a handy formula:

\[
a=LCA_{r0}(u,v),\quad
b=LCA_{r0}(u,r),\quad
c=LCA_{r0}(v,r).
\]

**The LCA under the new root r is the deepest vertex among a,b,c according to fixed-root `r0` depths.** This answers rerooted LCA using three fixed-root LCA queries; with a Sparse Table, it remains O(1) per query (constant factor 3). However, you must **prove and implement** this rerooting formula separately—not mutate the Euler tour in place.

## 15. Practice Questions

**Exercise 1 — Euler sequence.** For a tree where 0 has children 1,2, is the proper sequence for LCA→RMQ `[0,1,2]` or `[0,1,0,2,0]`?

*Answer:* **`[0,1,0,2,0]`**. You must record the parent after returning from each child.

**Exercise 2 — Length.** How many Euler elements does an N=11 vertex tree produce under this lesson's convention?

*Answer:* **2·11−1=21**.

**Exercise 3 — LCA from Euler slice.** Given `first[7]=3`, `first[9]=9`, and depths `[3,2,3,2,1,2,3]` on the slice, what is `LCA(7,9)`?

*Answer:* Minimum depth is 1, located at **vertex 1**, so **LCA=1**.

**Exercise 4 — Branches on opposite sides of root.** In the example tree, what is `LCA(7,10)`?

*Answer:* **0**, since 7 is in subtree 1 and 10 is in subtree 2.

**Exercise 5 — Same vertex.** What is `LCA(9,9)` by the RMQ formula?

*Answer:* **9**, because the slice from `first[9]` to itself contains a single Euler position.

**Exercise 6 — Sparse Table.** For a range of length 7, what is `k=floor(log2(7))`? How many intervals are used?

*Answer:* **k=2**, using **two intervals of length 4** covering the entire range, possibly overlapping.

**Exercise 7 — Why is overlapping min valid?** If two Sparse Table intervals overlap at some indices, does that corrupt min RMQ?

*Answer:* **No**. `min` is idempotent, so inspecting an element twice does not change the minimum. This does not hold for `sum`.

**Exercise 8 — Return index or value?** If RMQ returns only `depth=1`, is that enough to know which vertex is the LCA?

*Answer:* **No**. You need the **Euler position achieving the minimum**, from which `euler[index]` yields the ancestor ID.

**Exercise 9 — Distance.** Given `depth[7]=3`, `depth[9]=3`, and `LCA(7,9)=1` with `depth=1`, what is the distance?

*Answer:* **3+3−2·1=4 edges**.

**Exercise 10 — Depth vs. weight.** If edges have weights like 100 or −5, should `tourDepth` store total weights for RMQ?

*Answer:* **No**. LCA compares **edge-count depth**, not weight sums. Path weight sums belong separately in `rootSum`.

**Exercise 11 — Disconnected trees.** Can you call `LCA(7,10)` if 7 and 10 lie in different trees of a forest?

*Answer:* There is no **true LCA** in a shared rooted tree unless a super-root or separate convention is defined. Check `componentId` or follow the problem specification.

**Exercise 12 — Comparing with Binary Lifting.** If queries ask for the k-th ancestor of a vertex, does Euler-RMQ answer that directly via one min RMQ?

*Answer:* **Not directly**. Binary Lifting is generally more convenient for k-th ancestor queries; Euler-RMQ targets pairwise LCA.

**Exercise 13 — Correctness.** Why does the interval between two first occurrences contain no vertex with depth strictly less than the LCA's depth?

*Answer:* Because before reaching the second vertex, DFS cannot exit the entire subtree of the LCA and later re-enter to discover that vertex. The interval must include the LCA but cannot rise above it.

**Exercise 14 — Memory.** On the same static tree, how do Sparse Table and Segment Tree compare in RMQ memory cost?

*Answer:* Sparse Table is **O(N log N)**; Segment Tree is **O(N)**.

**Exercise 15 — Rerooting.** If the root changes after preprocessing, can you keep the same Euler sequence and just change `root`?

*Answer:* **No.** Ancestor relationships change; you must recompute or apply the proved three-LCA fixed-root rerooting formula.

**Exercise 16 — Cross-checking.** What are three independent ways to test LCA-RMQ correctness on small trees?

*Answer:* Verify the Euler sequence and `first`, cross-check **Sparse Table against Segment Tree**, and compare against a **slow parent-climbing oracle** for all vertex pairs.

**Summary:** LCA on a rooted tree reduces to RMQ by running DFS to construct an **Euler sequence of length `2N−1`**, recording vertices upon entry and **upon returning from each child**. Store `first[u]` and `tourDepth`; `LCA(u,v)` is the vertex at the **minimum-depth** position in the interval between their two first occurrences. **Sparse Table** provides O(N log N) preprocessing and **O(1) LCA**, while **Segment Tree** provides O(N) build and **O(log N) LCA**. Do not confuse the full Euler sequence with DFS preorder, never take min by vertex ID, and never apply directly to cyclic graphs or forests with unhandled components.