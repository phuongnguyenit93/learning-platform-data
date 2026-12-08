# Tree Rooting and Preorder/Postorder Processing

When working with **tree algorithms**, many computations become much simpler once you **choose one vertex as the root** and consider **parent–child** relationships. Anything that depends on the parent's result should be processed **before entering the children** (*preorder, top-down*); anything that depends on the children's results should be processed **after the children finish** (*postorder, bottom-up*). This distinction in timing is crucial for subtree sizes, subtree sums, depths, DP values, and ancestor queries.

This lesson belongs to the **Tree Algorithms** section of Computer Science Algorithms, directly covering **“Tree Rooting and Preorder/Postorder Processing”**. We will define rooting, build enter/exit DFS, prove the invariants, flatten a tree using preorder and `[tin,tout)` intervals, compare BFS/DFS, handle top-down/bottom-up processing, discuss rerooting, and examine edge cases. At the end is a complete, tested **Java 17+** program verified on all small labeled trees as well as many random trees and a 20,000-vertex path.

## 1. From an Undirected Tree to a Rooted Tree

An undirected tree is connected, acyclic, has n≥1 vertices, and has exactly n−1 edges. Between any two vertices there is a unique **simple path**. Before choosing a root, an edge (u,v) does not specify whether u is the parent of v or vice versa.

Choose a root r. For every vertex v≠r, **parent[v]** is the vertex immediately before v on the unique path from r to v. Any vertex w satisfying parent[w]=v is called a **child of v**. The code uses parent[r]=−1 for the root.

Concepts tied to the root:

- **depth[v]**: the number of edges from r to v; depth[r]=0.
- **Ancestor**: u lies on the path from r to v; this lesson allows u=v.
- **Subtree(v)**: v and all descendants of v under the chosen root.
- **Rooted leaf**: a vertex with no children. A root with degree 1 in the undirected tree can still have one child and is not a leaf in the rooted sense.

Choosing a root **does not modify the edge set**. The graph remains undirected and is usually still stored bidirectionally in an adjacency list; the parent–child relationship only establishes a conceptual direction for computation.

## 2. Input Contract: Must Be a Tree

Tree DFS typically iterates over all neighbors other than the **parent vertex**. That is safe because a tree has no cycles; if the input is actually a general graph with cycles, that pattern can revisit a vertex and loop forever. If the graph is disconnected, a single root cannot reach all vertices.

Therefore, the Java example accepts:

~~~text
n from 1 to 300000.
Vertices are integers 0..n-1.
The list has exactly n-1 undirected physical edges.
No self-loops, no parallel edges forming cycles.
All vertices belong to a single connected component.
root is a valid vertex.
weight has exactly n vertex weights of type long.
~~~

The code uses **DSU/Union-Find** to detect edges that form a cycle and simultaneously verify that all vertices are connected. Mathematically, **n−1 edges and acyclicity** are already sufficient to imply connectivity, but explicit verification makes the contract clear.

If the input is a **forest**, it cannot be rooted as a single connected tree in the sense above. You must choose **one root per component**, or use a virtual super-root according to the problem specification. You should not artificially connect components with no real edge just to obtain a single parent array.

## 3. Running Example: Seven-Vertex Tree

Given n=7, edges are inserted in the following order:

~~~text
(0,1), (0,2), (1,3), (1,4), (2,5), (5,6)
~~~

Choose root=0:

~~~text
          0
        /   \
       1     2
      / \     \
     3   4     5
                \
                 6
~~~

We have:

~~~text
parent = [-1,0,0,1,1,2,5]
depth  = [ 0,1,1,2,2,2,3]

subtree(1) = {1,3,4}
subtree(2) = {2,5,6}
subtree(0) = {0,1,2,3,4,5,6}
~~~

The order of edges in the adjacency list affects the **order in which children are visited**. If child 1 is visited before child 2, the preorder differs from visiting child 2 first. However, parent/depth, subtree vertex counts, and ancestor relationships **do not depend on adjacency order** when the root and edge set remain fixed.

## 4. Preorder: Processing on Entering a Vertex

**Preorder** records v as soon as it is **discovered**, before descending into any child:

~~~text
dfs(v, parent):
    ENTER(v)
    for each w adjacent to v:
        if w == parent: continue
        dfs(w, v)
~~~

For the example tree, visiting children in input order:

~~~text
preorder = [0,1,3,4,2,5,6]
~~~

**Property:** a vertex always appears **before all of its descendants**. Hence preorder is natural for computing values that depend on the parent:

~~~text
depth[child] = depth[parent] + 1
distFromRoot[child] = distFromRoot[parent]
                      + edgeWeight(parent,child)
~~~

Be careful to distinguish **edge weights** in the `distFromRoot` formula from **vertex weights** used to compute `subtreeSum` in the Java program. These are two different problems.

Preorder is not sorted in ascending vertex ID order, nor does it require depth to increase globally. DFS can go very deep down the first branch before returning to process another child at depth 1.

## 5. Postorder: Processing on Exiting a Vertex

**Postorder** records v **after all subtrees of v have finished**:

~~~text
dfs(v, parent):
    for each w adjacent to v:
        if w == parent: continue
        dfs(w, v)
    EXIT(v)
~~~

For the example tree:

~~~text
postorder = [3,4,1,6,5,2,0]
~~~

**Property:** every descendant appears **before its ancestors** in postorder. Therefore postorder is the natural order for bottom-up computations from children to parent:

~~~text
subtreeSize[v] = 1 + Σ subtreeSize[w]
subtreeSum[v]  = weight[v] + Σ subtreeSum[w]
                 (w ranges over direct children of v)
~~~

You must not compute these sums at enter(v), because the children's values are not yet complete. A single DFS with both enter and exit events can produce **both preorder and postorder in one pass**, without needing two separate DFS traversals.

## 6. How Preorder Differs from BFS and Depth Order

BFS from the root proceeds in increasing order of depth, so it can still correctly determine parent/depth on a tree. However, BFS order **differs from DFS preorder** in general:

~~~text
BFS:       [0,1,2,3,4,5,6]
Preorder:  [0,1,3,4,2,5,6]
Postorder: [3,4,1,6,5,2,0]
~~~

If you only need the edge distance to the root, BFS is sufficient. If you need **every subtree to occupy a contiguous segment in an array**, you cannot arbitrarily substitute BFS order for DFS preorder.

An ordering where **parents precede children** suffices for propagating information top-down. An ordering where **children precede parents** suffices for computing bottom-up sums. However, the stronger property that **every subtree is a contiguous segment** comes from DFS completing an entire subtree before moving to another branch.

## 7. Enter/Exit DFS with an Entry-Incremented Clock

Both processing passes can be combined in one compact form:

~~~text
clock = 0

dfs(v,p):
    parent[v] = p
    tin[v] = clock
    preorder[clock] = v
    clock++

    subtreeSize[v] = 1
    subtreeSum[v] = weight[v]

    for w adjacent to v:
        if w == p: continue
        depth[w] = depth[v] + 1
        dfs(w,v)
        subtreeSize[v] += subtreeSize[w]
        subtreeSum[v] += subtreeSum[w]

    tout[v] = clock
    postorder.add(v)
~~~

**Crucial clock convention:** `clock` **increments only on enter**, so `tin[v]` is the **position of v in preorder** and `tout[v]` is the **exclusive ending index**. Do not increment `clock` on exit.

There is another Euler tour convention that increments timestamps on both enter and exit. That convention is useful for other problems, but you **must not take `tout−tin` as the subtree size** if using 2n timestamps instead of n entry positions.

## 8. Iterative DFS Using Frames Instead of Deep Recursion

Recursive DFS is simple, but a path tree of height n−1 can overflow the JVM call stack (`StackOverflowError`). The complete code uses `ArrayDeque` and a **frame** storing:

~~~text
vertex        = current vertex
parent        = parent in the rooted tree
nextNeighbor  = index of the next unexamined neighbor
~~~

For each frame at the top of the stack:

1. If there are remaining neighbors, read a neighbor w and increment `nextNeighbor`.
2. If w equals `parent`, skip it so as not to traverse back along the parent edge.
3. If w is a child, set `parent[w]`, `depth[w]`, perform **ENTER(w)**, and push a new frame.
4. If no neighbors remain, perform **EXIT(v)**, pop the frame, and accumulate v's subtree results into its parent.

Unlike pushing all children immediately, a frame keeps the parent vertex **on the stack until all its subtrees finish**. This accurately simulates recursion and guarantees reliable exit timing.

**Invariant:** at `enter(v)`, `parent` and `depth` of v are already correct while counts/sums are initialized; at `exit(v)`, all descendants have exited and v's totals have received all contributions from its children. Every vertex is entered and exited exactly once because the input is verified to be a tree.

## 9. Computing Subtree Sizes

Let `subtreeSize[v]` be the number of vertices in the subtree of v, **including v itself**. Initially at `enter(v)`:

~~~text
subtreeSize[v] = 1
~~~

Each time a child w of v finishes:

~~~text
subtreeSize[v] += subtreeSize[w]
~~~

For the seven-vertex tree:

| Vertex | Children | subtreeSize |
| --- | --- | ---: |
| 3 | None | 1 |
| 4 | None | 1 |
| 1 | 3, 4 | 3 |
| 6 | None | 1 |
| 5 | 6 | 2 |
| 2 | 5 | 3 |
| 0 | 1, 2 | 7 |

Resulting array:

~~~text
subtreeSize = [7,3,3,1,1,2,1]
~~~

Two useful sanity checks: **subtreeSize[root]=n** and every leaf has subtree size 1. If a non-root vertex has subtree size equal to n in a multi-vertex tree, you may have misidentified the root or accumulated toward the parent incorrectly.

## 10. Computing Subtree Sums with Negative Numbers

Each vertex has a weight `weight[v]`. The goal is to compute the sum of **vertex weights** in the subtree:

~~~text
subtreeSum[v] = weight[v] + Σ subtreeSum[w]
                                   where w is a child of v.
~~~

Example:

~~~text
weight = [5,-2,3,7,1,-4,6]

sum[3]=7
sum[4]=1
sum[1]=-2+7+1=6

sum[6]=6
sum[5]=-4+6=2
sum[2]=3+2=5

sum[0]=5+6+5=16

subtreeSum = [16,6,5,7,1,2,6].
~~~

Negative numbers do not invalidate the formula, because every subtree is the **disjoint** union of its root vertex and the subtrees of its children. The arithmetic type must be wide enough: the code uses `long` and `Math.addExact` to **detect overflow** instead of silently producing wrong results. If the result or an intermediate sum exceeds `long` bounds, the API throws `ArithmeticException`; problems with very large sums should consider `BigInteger` or input constraints.

## 11. Flattening the Tree with Preorder

With the clock incremented only on enter:

~~~text
tin[v]  = position of v in preorder.
tout[v] = position immediately after the last vertex in subtree(v).

subtree(v) corresponds to the half-open interval:
preorder[tin[v] .. tout[v])

subtreeSize[v] = tout[v] - tin[v].
~~~

Example:

~~~text
preorder = [0,1,3,4,2,5,6]
index    =  0 1 2 3 4 5 6

tin  = [0,1,4,2,3,5,6]
tout = [7,4,7,3,4,7,7]

subtree(1) = preorder[1..4) = [1,3,4]
subtree(2) = preorder[4..7) = [2,5,6]
subtree(5) = preorder[5..7) = [5,6].
~~~

Because DFS **completes the entire current child branch before starting another branch**, all vertices in the same subtree appear contiguously. This is the foundation for turning **subtree queries** into **array range queries**.

If we set `flattened[tin[v]]=weight[v]`, the subtree sum at v is the range sum `flattened[tin[v]..tout[v])`. For static data, **prefix sums** answer each query in O(1). For vertex weight updates and subtree sum queries, a Fenwick tree or segment tree over the flattened array is a natural choice.

## 12. Ancestor Checks with tin/tout

With the same root, two vertices u,v satisfy that u is an ancestor of v (including u=v) if and only if:

~~~text
tin[u] <= tin[v] && tin[v] < tout[u]
~~~

Explanation: all vertices in `subtree(u)` occupy the interval `[tin[u],tout[u])`, and v belongs to `subtree(u)` exactly when `tin[v]` lies in that interval. After preprocessing, this check takes O(1) time.

Example:

~~~text
isAncestor(1,4) = true.
isAncestor(2,4) = false.
isAncestor(5,6) = true.
isAncestor(0,0) = true under the non-strict convention.
~~~

Two subtrees in a rooted tree are either **nested** (one vertex is an ancestor of the other) or **disjoint** (in different branches). Therefore their half-open intervals are also either nested or disjoint; no two subtrees partially overlap without one containing the other.

If a problem asks for a **strict ancestor**, add the condition `u!=v`. If you change the root, you must recompute or re-derive `tin/tout` for the new root; never keep the old arrays while interpreting subtrees under a different root.

## 13. Proof of Correctness for Preorder and Postorder

The input is a connected, acyclic tree. The root is entered first, with `parent[root]=−1` and `depth[root]=0`.

When stepping from parent v down to a neighbor w other than v's parent, the unique path from `root` to w passes through v. Because there are no cycles, w has never been discovered via another branch. Thus setting `parent[w]=v` and `depth[w]=depth[v]+1` is valid. w is recorded in preorder **after v**.

The frame for v remains on the stack until all neighbors are processed; therefore every subtree is completely processed before v exits. v is recorded in postorder **after all its children and descendants**.

Every vertex other than `root` has exactly one parent on the path to `root` and is visited once; because the tree is connected, every vertex is visited. Hence:

~~~text
Both preorder and postorder are permutations of 0..n-1.
preorder[0] = root.
postorder[n-1] = root.
For every v != root:
    position of parent[v] in preorder < position of v.
    position of parent[v] in postorder > position of v.
~~~

The Java test suite verifies these invariants across thousands of trees, not just on a single diagram example.

## 14. Proof of Correctness for Subtree Aggregation

Proof by induction along **postorder**.

**Base case:** a leaf has no children. `subtreeSize[leaf]=1` and `subtreeSum[leaf]=weight[leaf]` hold because its subtree contains only itself.

**Inductive step:** assume that for every child w of v, the values are complete and correct. Since it is a tree, the subtrees of direct children are **disjoint**, and their union together with `{v}` equals `subtree(v)`. Therefore:

~~~text
subtreeSize[v] = 1 + Σ subtreeSize[w].
subtreeSum[v] = weight[v] + Σ subtreeSum[w].
~~~

This is exact because each child is added once. The algorithm exits v only after all children finish, so all inductive prerequisites are satisfied.

At the root, `subtreeSize[root]=n` and `subtreeSum[root]` is the total weight of the entire tree. This is not a “lucky sum” but a structural consequence of trees.

## 15. Rerooting Changes Subtrees, Not the Edge Set

If we move the root from 0 to 2 in the example:

~~~text
          2
        /   \
       0     5
       |      \
       1       6
      / \
     3   4
~~~

We get:

~~~text
new parent = [2,0,-1,1,1,2,5].
subtree(0) = {0,1,3,4} so subtreeSize[0]=4.
subtreeSize[2]=7.
subtreeSum[2]=16.
~~~

When `root=0`, `subtreeSize[0]=7`; when `root=2`, `subtreeSize[0]=4`. **Root-dependent values**: `parent`, `depth`, subtrees, `tin/tout`. **Invariant quantities**: vertex/edge counts, undirected paths, and the total weight of the entire tree.

If there are many rerooting requests, re-running DFS from scratch takes O(n) per request. For suitable objective functions, **rerooting DP** can compute answers for all roots in two bottom-up/top-down passes, though that is an extension topic. You must never automatically reuse subtree segments from an old root without a transformation formula.

## 16. Distinguishing Top-Down and Bottom-Up Processing

| Problem | Dependency | Appropriate Order |
| --- | --- | --- |
| parent, depth | Parent already known | Preorder / enter |
| distanceFromRoot | Parent distance and edge weight | Preorder |
| prefix label from root | Parent state | Preorder |
| subtreeSize | Sizes of all children | Postorder / exit |
| subtreeSum | Subtree sums of all children | Postorder |
| height[v] | 1+max(height[child]) | Postorder |
| DP counting configurations in subtree | Children's DP results | Usually postorder |
| DP computing quantities for all roots | Children's results and outside-subtree part | Usually one postorder pass + one preorder pass |
| Subtree sum queries | Preorder interval and segment structure | Enter/exit DFS |

Do not mechanically apply “always do preorder then postorder.” Look at the **dependency graph** of the state: if v needs its children's results, wait for the children to finish; if a child needs v's result, compute it at the parent first.

## 17. Complexity and Stack Overflow Risk

For an n-vertex tree with m=n−1 edges:

- Building the adjacency list: O(n), totaling 2(n−1) entries.
- Tree validation with DSU: O(n α(n)) amortized, where α is the very slowly growing inverse Ackermann function.
- Iterative DFS: **O(n)** time because each vertex is entered and exited once, and each edge is examined from at most two directions.
- `parent`, `depth`, `tin`, `tout`, `preorder`, `postorder`, `subtreeSize`, `subtreeSum`, and stack arrays: **O(n)** space.
- `isAncestor` after preprocessing: O(1).
- `subtreeSum` query with static weights: O(1).
- If DSU validation is omitted because the input is guaranteed to be a tree, the entire rooting/traversal takes O(n) time and O(n) space.

On a path tree, recursive DFS can nest n calls deep and trigger `StackOverflowError`. **Iterative DFS using a heap-allocated stack** avoids that call-stack failure while still using O(n) memory, which is explicit and manageable.

## 18. Java 17+: Complete Program

Save the code below in a file named **RootedTreeTraversals.java**. The class takes an undirected tree and **vertex** weights, validates the input with DSU, roots the tree at the specified root, and runs iterative DFS with `Frame(vertex,parent,nextNeighbor)`. The algorithm records:

- `parent/depth` when stepping from parent to child;
- `preorder` and `tin` on the enter event;
- `postorder` and `tout` on the exit event;
- `subtreeSize/subtreeSum` initialized on enter and accumulated from child to parent on child exit.

The `Analysis` record provides **defensive copies** for the arrays, along with `isAncestor` using half-open intervals. The code independently tests `parent/depth`, subtree sets, weight sums, preorder/postorder, and a deep tree case.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;

public final class RootedTreeTraversals {
    public record Edge(int u, int v) { }

    public record Analysis(int root, int[] parent, int[] depth,
                           int[] preorder, int[] postorder,
                           int[] tin, int[] tout,
                           int[] subtreeSize, long[] subtreeSum) {
        public Analysis {
            parent = parent.clone();
            depth = depth.clone();
            preorder = preorder.clone();
            postorder = postorder.clone();
            tin = tin.clone();
            tout = tout.clone();
            subtreeSize = subtreeSize.clone();
            subtreeSum = subtreeSum.clone();
        }

        @Override public int[] parent() { return parent.clone(); }
        @Override public int[] depth() { return depth.clone(); }
        @Override public int[] preorder() { return preorder.clone(); }
        @Override public int[] postorder() { return postorder.clone(); }
        @Override public int[] tin() { return tin.clone(); }
        @Override public int[] tout() { return tout.clone(); }
        @Override public int[] subtreeSize() { return subtreeSize.clone(); }
        @Override public long[] subtreeSum() { return subtreeSum.clone(); }

        public boolean isAncestor(int ancestor, int descendant) {
            int n = parent.length;
            if (ancestor < 0 || ancestor >= n ||
                    descendant < 0 || descendant >= n) {
                throw new IllegalArgumentException("invalid vertex");
            }
            return tin[ancestor] <= tin[descendant] &&
                    tin[descendant] < tout[ancestor];
        }
    }

    private static final class Frame {
        final int vertex;
        final int parent;
        int nextNeighbor;

        Frame(int vertex, int parent) {
            this.vertex = vertex;
            this.parent = parent;
        }
    }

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

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean union(int a, int b) {
            int x = find(a), y = find(b);
            if (x == y) {
                return false;
            }
            if (size[x] < size[y]) {
                int temp = x;
                x = y;
                y = temp;
            }
            parent[y] = x;
            size[x] += size[y];
            return true;
        }
    }

    private RootedTreeTraversals() { }

    public static Analysis analyze(int n, List<Edge> edges,
                                   long[] weight, int root) {
        if (n < 1 || n > 300_000 || edges == null ||
                edges.size() != n - 1 || weight == null ||
                weight.length != n || root < 0 || root >= n) {
            throw new IllegalArgumentException("invalid tree arguments");
        }
        DSU dsu = new DSU(n);
        List<List<Integer>> adjacency = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            adjacency.add(new ArrayList<>());
        }
        for (Edge edge : edges) {
            if (edge == null || edge.u() < 0 || edge.u() >= n ||
                    edge.v() < 0 || edge.v() >= n ||
                    !dsu.union(edge.u(), edge.v())) {
                throw new IllegalArgumentException("not a simple tree");
            }
            adjacency.get(edge.u()).add(edge.v());
            adjacency.get(edge.v()).add(edge.u());
        }
        int representative = dsu.find(root);
        for (int v = 0; v < n; v++) {
            if (dsu.find(v) != representative) {
                throw new IllegalArgumentException("disconnected graph");
            }
        }

        int[] parent = new int[n];
        int[] depth = new int[n];
        int[] preorder = new int[n];
        int[] postorder = new int[n];
        int[] tin = new int[n];
        int[] tout = new int[n];
        int[] size = new int[n];
        long[] sum = new long[n];
        Arrays.fill(parent, -1);

        ArrayDeque<Frame> stack = new ArrayDeque<>();
        stack.push(new Frame(root, -1));
        size[root] = 1;
        sum[root] = weight[root];
        tin[root] = 0;
        preorder[0] = root;
        int preCount = 1, postCount = 0;

        while (!stack.isEmpty()) {
            Frame frame = stack.peek();
            int v = frame.vertex;
            List<Integer> neighbors = adjacency.get(v);
            if (frame.nextNeighbor < neighbors.size()) {
                int w = neighbors.get(frame.nextNeighbor++);
                if (w == frame.parent) {
                    continue;
                }
                parent[w] = v;
                depth[w] = depth[v] + 1;
                tin[w] = preCount;
                preorder[preCount++] = w;
                size[w] = 1;
                sum[w] = weight[w];
                stack.push(new Frame(w, v));
            } else {
                stack.pop();
                postorder[postCount++] = v;
                tout[v] = preCount;
                if (frame.parent != -1) {
                    size[frame.parent] += size[v];
                    sum[frame.parent] =
                            Math.addExact(sum[frame.parent], sum[v]);
                }
            }
        }
        if (preCount != n || postCount != n) {
            throw new AssertionError("tree traversal incomplete");
        }
        return new Analysis(root, parent, depth, preorder, postorder,
                            tin, tout, size, sum);
    }

    private static List<Edge> decodePrufer(int n, int code) {
        if (n == 1) {
            return List.of();
        }
        int[] degree = new int[n];
        Arrays.fill(degree, 1);
        int[] sequence = new int[n - 2];
        for (int i = 0; i < sequence.length; i++) {
            sequence[i] = code % n;
            code /= n;
            degree[sequence[i]]++;
        }
        List<Edge> edges = new ArrayList<>();
        for (int next : sequence) {
            int leaf = 0;
            while (degree[leaf] != 1) {
                leaf++;
            }
            edges.add(new Edge(leaf, next));
            degree[leaf]--;
            degree[next]--;
        }
        int left = -1, right = -1;
        for (int i = 0; i < n; i++) {
            if (degree[i] == 1) {
                if (left == -1) {
                    left = i;
                } else {
                    right = i;
                }
            }
        }
        edges.add(new Edge(left, right));
        return edges;
    }

    private static void checkAgainstIndependentOracle(int n,
                     List<Edge> edges, long[] weight, int root) {
        Analysis a = analyze(n, edges, weight, root);
        int[] parent = a.parent(), depth = a.depth();
        int[] pre = a.preorder(), post = a.postorder();
        int[] tin = a.tin(), tout = a.tout();
        int[] size = a.subtreeSize();
        long[] sum = a.subtreeSum();

        List<List<Integer>> adj = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            adj.add(new ArrayList<>());
        }
        for (Edge e : edges) {
            adj.get(e.u()).add(e.v());
            adj.get(e.v()).add(e.u());
        }
        int[] bfsParent = new int[n], bfsDepth = new int[n];
        Arrays.fill(bfsParent, -2);
        bfsParent[root] = -1;
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        queue.add(root);
        while (!queue.isEmpty()) {
            int v = queue.remove();
            for (int w : adj.get(v)) {
                if (bfsParent[w] == -2) {
                    bfsParent[w] = v;
                    bfsDepth[w] = bfsDepth[v] + 1;
                    queue.add(w);
                }
            }
        }
        if (!Arrays.equals(parent, bfsParent) ||
                !Arrays.equals(depth, bfsDepth)) {
            throw new AssertionError("parent/depth mismatch");
        }

        boolean[] seenPre = new boolean[n], seenPost = new boolean[n];
        int[] postPosition = new int[n];
        for (int i = 0; i < n; i++) {
            if (pre[i] < 0 || pre[i] >= n || seenPre[pre[i]] ||
                    post[i] < 0 || post[i] >= n || seenPost[post[i]]) {
                throw new AssertionError("order is not a permutation");
            }
            seenPre[pre[i]] = true;
            seenPost[post[i]] = true;
            postPosition[post[i]] = i;
            if (tin[pre[i]] != i) {
                throw new AssertionError("tin/preorder disagreement");
            }
        }
        if (pre[0] != root || post[n - 1] != root) {
            throw new AssertionError("root order mismatch");
        }

        for (int v = 0; v < n; v++) {
            boolean[] reachable = new boolean[n];
            ArrayDeque<Integer> frontier = new ArrayDeque<>();
            reachable[v] = true;
            frontier.add(v);
            int count = 0;
            long total = 0;
            while (!frontier.isEmpty()) {
                int x = frontier.remove();
                count++;
                total = Math.addExact(total, weight[x]);
                for (int y : adj.get(x)) {
                    if ((x == v && y == bfsParent[v]) ||
                            (x == bfsParent[v] && y == v)) {
                        continue;
                    }
                    if (!reachable[y]) {
                        reachable[y] = true;
                        frontier.add(y);
                    }
                }
            }
            if (count != size[v] || total != sum[v] ||
                    tout[v] - tin[v] != count) {
                throw new AssertionError("subtree oracle mismatch");
            }
            if (v != root &&
                    (tin[parent[v]] >= tin[v] ||
                     postPosition[parent[v]] <= postPosition[v])) {
                throw new AssertionError("parent order mismatch");
            }

            for (int u = 0; u < n; u++) {
                boolean ancestor = false;
                for (int x = u; x != -1; x = bfsParent[x]) {
                    if (x == v) {
                        ancestor = true;
                        break;
                    }
                }
                boolean interval = tin[v] <= tin[u] && tin[u] < tout[v];
                if (a.isAncestor(v, u) != ancestor ||
                        interval != ancestor || reachable[u] != ancestor) {
                    throw new AssertionError("ancestor/interval mismatch");
                }
            }
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input was accepted");
    }

    private static void verify() {
        int exhaustive = 0;
        for (int n = 1; n <= 6; n++) {
            int treeCount = n == 1 ? 1 : 1;
            for (int i = 0; i < n - 2; i++) {
                treeCount *= n;
            }
            for (int code = 0; code < treeCount; code++) {
                List<Edge> edges = decodePrufer(n, code);
                long[] weights = new long[n];
                for (int v = 0; v < n; v++) {
                    weights[v] = (v * 7L + code) % 13 - 6;
                }
                for (int root = 0; root < n; root++) {
                    checkAgainstIndependentOracle(n, edges, weights, root);
                    exhaustive++;
                }
            }
        }

        Random random = new Random(3132026L);
        int seeded = 0;
        for (int trial = 0; trial < 300; trial++) {
            int n = 7 + random.nextInt(20);
            List<Edge> edges = new ArrayList<>();
            for (int v = 1; v < n; v++) {
                edges.add(new Edge(v, random.nextInt(v)));
            }
            Collections.shuffle(edges, random);
            long[] weights = new long[n];
            for (int v = 0; v < n; v++) {
                weights[v] = random.nextInt(41) - 20;
            }
            checkAgainstIndependentOracle(n, edges, weights,
                    random.nextInt(n));
            seeded++;
        }

        int n = 20_000;
        List<Edge> chain = new ArrayList<>();
        long[] unitWeight = new long[n];
        Arrays.fill(unitWeight, 1);
        for (int v = 1; v < n; v++) {
            chain.add(new Edge(v - 1, v));
        }
        Analysis longChain = analyze(n, chain, unitWeight, n - 1);
        if (longChain.preorder()[0] != n - 1 ||
                longChain.postorder()[n - 1] != n - 1 ||
                longChain.subtreeSize()[n - 1] != n ||
                longChain.subtreeSum()[n - 1] != n ||
                longChain.depth()[0] != n - 1) {
            throw new AssertionError("deep iterative DFS failed");
        }

        expectInvalid(() -> analyze(0, List.of(), new long[0], 0));
        expectInvalid(() -> analyze(2, List.of(), new long[2], 0));
        expectInvalid(() -> analyze(2, List.of(new Edge(0, 0)),
                                   new long[2], 0));
        expectInvalid(() -> analyze(2, List.of(new Edge(0, 2)),
                                   new long[2], 0));
        expectInvalid(() -> analyze(3, List.of(new Edge(0, 1),
                              new Edge(0, 1)), new long[3], 0));
        expectInvalid(() -> analyze(4, List.of(new Edge(0, 1),
                    new Edge(1, 2), new Edge(2, 0)), new long[4], 0));
        expectInvalid(() -> analyze(2, List.of(new Edge(0, 1)),
                                   new long[2], -1));
        expectInvalid(() -> analyze(2, List.of(new Edge(0, 1)),
                                   new long[1], 0));
        try {
            analyze(2, List.of(new Edge(0, 1)),
                    new long[] {Long.MAX_VALUE, 1}, 0);
            throw new AssertionError("overflow was not detected");
        } catch (ArithmeticException expected) {
        }

        Analysis sample = analyze(2, List.of(new Edge(0, 1)),
                                  new long[] {3, 4}, 0);
        int[] external = sample.parent();
        external[1] = 123;
        if (sample.parent()[1] != 0) {
            throw new AssertionError("defensive copy failed");
        }

        System.out.println("Verified " + exhaustive +
                " exhaustive rooted trees: PASS");
        System.out.println("Verified " + seeded +
                " seeded trees: PASS");
        System.out.println("Deep chain of " + n + " vertices: PASS");
        System.out.println("Invalid inputs and defensive copies: PASS");
    }

    public static void main(String[] args) {
        List<Edge> edges = List.of(new Edge(0, 1), new Edge(0, 2),
                new Edge(1, 3), new Edge(1, 4),
                new Edge(2, 5), new Edge(5, 6));
        long[] weight = {5, -2, 3, 7, 1, -4, 6};
        Analysis a = analyze(7, edges, weight, 0);
        System.out.println("Preorder: " + Arrays.toString(a.preorder()));
        System.out.println("Postorder: " + Arrays.toString(a.postorder()));
        System.out.println("Parent: " + Arrays.toString(a.parent()));
        System.out.println("Depth: " + Arrays.toString(a.depth()));
        System.out.println("tin: " + Arrays.toString(a.tin()));
        System.out.println("tout: " + Arrays.toString(a.tout()));
        System.out.println("subtreeSize: " +
                Arrays.toString(a.subtreeSize()));
        System.out.println("subtreeSum: " +
                Arrays.toString(a.subtreeSum()));
        System.out.println("1 ancestor of 4: " +
                a.isAncestor(1, 4));
        System.out.println("2 ancestor of 4: " +
                a.isAncestor(2, 4));
        System.out.println("Preorder segment of subtree(1): " +
                Arrays.toString(Arrays.copyOfRange(a.preorder(),
                        a.tin()[1], a.tout()[1])));
        Analysis rerooted = analyze(7, edges, weight, 2);
        System.out.println("Root 2 parent: " +
                Arrays.toString(rerooted.parent()));
        System.out.println("Root 2 subtreeSize(0): " +
                rerooted.subtreeSize()[0]);
        System.out.println("Root 2 total weight: " +
                rerooted.subtreeSum()[2]);
        verify();
    }

}
~~~

Compile and run:

~~~bash
javac RootedTreeTraversals.java
java RootedTreeTraversals
~~~

**Exact observed stdout:**

~~~text
Preorder: [0, 1, 3, 4, 2, 5, 6]
Postorder: [3, 4, 1, 6, 5, 2, 0]
Parent: [-1, 0, 0, 1, 1, 2, 5]
Depth: [0, 1, 1, 2, 2, 2, 3]
tin: [0, 1, 4, 2, 3, 5, 6]
tout: [7, 4, 7, 3, 4, 7, 7]
subtreeSize: [7, 3, 3, 1, 1, 2, 1]
subtreeSum: [16, 6, 5, 7, 1, 2, 6]
1 ancestor of 4: true
2 ancestor of 4: false
Preorder segment of subtree(1): [1, 3, 4]
Root 2 parent: [2, 0, -1, 1, 1, 2, 5]
Root 2 subtreeSize(0): 4
Root 2 total weight: 16
Verified 8477 exhaustive rooted trees: PASS
Verified 300 seeded trees: PASS
Deep chain of 20000 vertices: PASS
Invalid inputs and defensive copies: PASS
~~~

In the output, `preorder[0]=0`, `postorder[6]=0`, the subtree of 1 is the interval `[1,4)` containing `[1,3,4]`, and the root sum is 16. After rerooting at 2, `parent` changes and `subtreeSize[0]=4` while the total tree weight remains 16.

## 19. Independent Oracle for Parent, Depth, and Subtrees

To test accurately, you should not just write another DFS using the same formula and compare the two outputs. The program builds an independent **BFS** from `root` to obtain `parent/depth`, because a tree has a **unique path** from `root` to every vertex.

For each vertex v, to verify `subtree(v)`:

1. If v≠root, **remove only the edge connecting v to parent[v]**.
2. Run BFS from v in the graph after removing that edge.
3. The connected component containing v is exactly `subtree(v)`.
4. Count the vertices and sum the weights from this independent set, then compare against `subtreeSize[v]` and `subtreeSum[v]`.
5. Compare against the number of positions in `[tin[v],tout[v])` and ancestor relationships derived from the BFS parent paths.

Combined with checking that `preorder/postorder` are **permutations** and that parents appear in the proper relative order, the test suite catches parent-overwriting bugs, incorrect subtree calculations, wrong half-open intervals, or incomplete exit ordering.

## 20. Exhaustive Testing on All Small Labeled Trees

Using **Prüfer codes**: for n≥2, each labeled undirected tree on n vertices corresponds to a sequence of n−2 elements, each in `0..n−1`. Hence there are n^(n−2) distinct trees. For n=1, there is one single-vertex tree.

The code decodes every Prüfer sequence for n=1..6, and for **each tree** tests **every root**:

~~~text
n=1:    1 tree x 1 root =    1.
n=2:    1 tree x 2 roots =   2.
n=3:    3 trees x 3 roots =  9.
n=4:   16 trees x 4 roots = 64.
n=5:  125 trees x 5 roots = 625.
n=6: 1296 trees x 6 roots = 7776.

Total = 8477 rooted-tree test cases.
~~~

Weights are generated deterministically and include negative, zero, and positive values. Each case is compared against the BFS/parent-edge-removal oracle, and intervals are verified for all pairs u,v.

**8,477 is the number of `(tree, root)` test pairs**, not the number of distinct undirected trees. Testing every choice of root is critical for catching code that only works when `root=0` or when the root has large degree.

## 21. Testing Other Tree Shapes and Boundary Inputs

The code generates 300 trees using `Random(3132026L)` with sizes n from 7 to 26; for v=1..n−1, it connects v to a vertex with index smaller than v to guarantee a tree, then **shuffles the edge list** before analysis. The root is chosen randomly, vertex weights range from −20 to 20, and all results are cross-checked against the independent oracle.

Additionally, the program builds a **20,000-vertex path** and places the root at endpoint n−1; it expects `depth[0]=19,999`, `subtreeSize[root]=20,000`, and `subtreeSum[root]=20,000` when all vertex weights equal 1. The iterative implementation passes this test without overflowing the call stack.

Invalid inputs are rejected: n=0; missing edges; self-loops; out-of-range endpoints; two duplicate edges forming a cycle; a triangle plus an isolated vertex; negative root; and wrongly sized weight arrays. `long` overflow is detected via `ArithmeticException`. Mutating arrays copied from the record must not alter the internally stored results.

## 22. Common Mistakes

1. Mistaking a cyclic graph for a tree and only skipping `parent`, causing infinite loops or duplicate visits.
2. Leaving the root unspecified while using root-dependent concepts.
3. Forgetting `parent[root]=−1` and `depth[root]=0`.
4. Forgetting to skip the edge from v back to `parent[v]` in an undirected adjacency list.
5. Computing `subtreeSum` or `subtreeSize` too early before all children have finished.
6. Forgetting to count v itself in `subtreeSize`; leaves must have size=1.
7. Mixing **vertex** weights with **edge** weights.
8. Incrementing `clock` on exit as well and still applying `tout−tin=subtreeSize`.
9. Confusing `[tin,tout)` with `[tin,tout]` inclusive of the last element.
10. Treating BFS or increasing-depth order as DFS preorder and applying subtree range queries.
11. Iterating children with a stack without preserving frame-based enter/exit timing.
12. Claiming preorder and postorder are unique regardless of child ordering.
13. Reusing `parent/tin/tout` after rerooting without recomputing.
14. Using recursive DFS on a path of hundreds of thousands of vertices, causing `StackOverflowError`.
15. Using `int` to sum large weights or failing to detect overflow.
16. Failing to test n=1, a leaf root, a star tree, or a path tree.
17. Checking only the root value without checking individual subtrees and parent/child ordering.
18. Confusing postorder with “all vertices sorted by decreasing depth.” What is required is that every **child precedes its parent**, not a global decreasing-depth order.

## 23. Practice Exercises

**Exercise 1:** Draw the example tree and trace ENTER/EXIT events, preorder/postorder, and parent/depth. Explain why postorder ends with the root.

**Exercise 2:** Compute `subtreeSize` and `subtreeSum` for the vertices in the example. Verify `subtreeSize=[7,3,3,1,1,2,1]` and `subtreeSum=[16,6,5,7,1,2,6]`.

**Exercise 3:** Given `tin=[0,1,4,2,3,5,6]` and `tout=[7,4,7,3,4,7,7]`, find the intervals for `subtree(1)` and `subtree(5)`; check `isAncestor(1,4)`, `isAncestor(2,4)`, and `isAncestor(5,6)`.

**Exercise 4:** Set `root=2` instead of 0, and compute the new `parent` and `subtreeSize` at vertex 0. Explain the root dependence of subtrees.

**Exercise 5:** Define `height[v]=0` for leaves and `height[v]=1+max(height[child])` for other nodes. Write a bottom-up aggregation in postorder.

**Exercise 6:** Add weights to each edge and compute `distanceFromRoot` in preorder. Explain how this differs from vertex-weight `subtreeSum`.

**Exercise 7:** Using `flattened[tin[v]]=weight[v]`, build a prefix sum to answer static subtree sums in O(1). Extend to a Fenwick tree when a vertex weight can be updated.

**Exercise 8:** Implement frame-based iterative DFS with `nextNeighbor` yourself and run it on a 20,000-vertex path. Compare with recursion regarding `StackOverflowError` risk.

**Exercise 9:** Construct a graph with n=4 and m=3 where three edges form a triangle and the last vertex is isolated. Explain why m=n−1 is insufficient to conclude a graph is a tree before verifying connectivity.

**Exercise 10:** Write an independent verifier using parent-edge deletion followed by BFS to check each vertex's subtree. Test star trees, path trees, a single-vertex tree, and all roots.

**Conclusion:** **Tree rooting** transforms the view of an undirected graph into a parent–child hierarchy. **Preorder** computes quantities that depend on the parent; **postorder** aggregates quantities that depend on the children. A single DFS with enter/exit events can produce `parent/depth`, `preorder/postorder`, subtree sizes/sums, and half-open `[tin,tout)` intervals in one pass. Understanding the invariants “parents before children / children before parents” and “every subtree is a contiguous segment in preorder” is the essential foundation for tree DP, subtree queries, and rerooting problems later on.
