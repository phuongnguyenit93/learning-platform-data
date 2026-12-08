# K-th Ancestor via Binary Lifting

## Learning Objectives

**Binary lifting** (*doubling*) is a preprocessing technique in **Tree Algorithms** used to quickly answer the question:

> “Which vertex is the **k-th ancestor** of vertex v?”

Instead of walking up parent edges one by one from v k times, we precompute ancestors at distances **1, 2, 4, 8, 16, ... edges** above v, then decompose k into a sum of powers of 2. This approach typically achieves **O(n log n) preprocessing**, **O(n log n) memory**, and **O(log n) worst-case time per query**, where n is the number of vertices. It is especially effective when many queries are asked on the same static tree or forest.

After this lesson, you will be able to:

1. Distinguish **direct parent**, **ancestor**, **k-th ancestor**, **depth**, **root**, and **lowest common ancestor** (*LCA*).
2. Represent a rooted tree using `parent[v]`, understanding acyclicity and the at-most-one-parent condition.
3. Build the table `up[j][v]`, the ancestor `2^j` edges above v, via the **doubling** recurrence.
4. Answer k-th ancestor queries using **bit decomposition of k**, handling k=0, k larger than depth, and nonexistent ancestors.
5. Preprocess a tree using **non-recursive** DFS/BFS, avoiding call-stack overflow on deep path trees.
6. Extend to forests with multiple roots and detect invalid parent inputs, self-parents, or cycles.
7. Understand how to **lift two vertices to the same depth** and find **LCA in O(log n)** using the same jump table.
8. Write a complete **Java 17+** program with input validation, deterministic queries, and verifiable stdout.
9. Prove correctness, analyze complexity, avoid overflow during bit shifts, and recognize when the algorithm is inappropriate.
10. Apply it to edge-count distances, ancestor checks, and static tree query problems.

---

## 1. Rooted Tree Model

### 1.1. From an Undirected Tree to a Rooted Tree

A **tree** is a connected, acyclic undirected graph. With n vertices, a tree has exactly n−1 edges (n≥1). Once we **choose a vertex r as the root**, every remaining vertex has a unique **direct parent**: the neighbor toward r along the unique simple path.

Example:

```text
           0
         /   \
        1     2
       / \   / \
      3   4 5   6
     / \    |   |
    7   8   9  10
```

This tree is rooted at 0 and has 11 vertices. We have:

```text
parent[0] = -1
parent[1] = 0, parent[2] = 0
parent[3] = 1, parent[4] = 1
parent[5] = 2, parent[6] = 2
parent[7] = 3, parent[8] = 3
parent[9] = 5, parent[10] = 6
```

The convention `-1` means **no parent**; it is not a real vertex. If vertices are 1-based, many problems use 0 as the sentinel; choose one convention and stick to it consistently.

### 1.2. Parents and Ancestors

- The **direct parent** of v is the vertex one step upward.
- The **grandparent** is the 2nd ancestor: the parent of the parent.
- The **k-th ancestor** is the vertex reached after exactly k steps from the current vertex to its parent.
- The **root** has no parent; stepping past the root yields nonexistent.

Exact definition:

\[
ancestor(v,0)=v,
\]

\[
ancestor(v,k)=parent(ancestor(v,k-1))
\quad(k\ge1),
\]

where if an earlier step already has no vertex, the result remains **nonexistent**.

**Important k=0 convention:** the 0-th ancestor of v is **v itself**. Some problems count differently, so always read the problem definition before applying formulas.

### 1.3. Depth

`depth[v]` is the **number of edges** from the tree's root to v:

\[
depth[root]=0,\qquad
depth[child]=depth[parent]+1.
\]

For the tree above:

```text
depth[0] = 0
depth[1] = depth[2] = 1
depth[3] = depth[4] = depth[5] = depth[6] = 2
depth[7] = depth[8] = depth[9] = depth[10] = 3
```

Moving to the k-th ancestor decreases depth by exactly k if that ancestor exists. Thus:

\[
k>depth[v]\implies ancestor(v,k)=-1.
\]

This is a very effective boundary check before reading any entry of the jump table.

### 1.4. When Do We Use a “Forest”?

A **rooted forest** consists of multiple disjoint trees, each with its own root. Additional example:

```text
    11
    |
    12
```

Then we have **13 vertices** in two separate trees:

- The first tree is rooted at 0, containing 0 through 10.
- The second tree is rooted at 11, containing 11 and 12.

Binary lifting still works **independently on each tree**. An ancestor of v can never jump into another tree. When querying the LCA of two vertices in different trees, the answer must be **nonexistent**.

### 1.5. Not Every Graph Is a Parent Tree

A general graph with cycles or a vertex with multiple parents does not immediately yield a consistent `parent[v]` definition for binary lifting. If the input is an **undirected graph**, you must verify it is a tree/forest and **choose roots** and traverse to construct `parent`.

If the input is a **DAG** with multiple paths to the same vertex, the notion of “k-th ancestor” based on a **unique parent** is not naturally defined. Binary lifting here assumes we already have a **parent relation forming a forest**, rather than arbitrarily picking one neighbor as parent in an arbitrary graph.

---

## 2. Naive Solution: Walk Up k Times

Once you have the `parent[]` array, the direct approach is:

```text
kthAncestorNaive(v,k):
    if k < 0: report error
    repeat k times:
        if v == -1:
            return -1
        v = parent[v]
    return v
```

Example for vertex 8:

```text
8 -> 3 -> 1 -> 0 -> -1
```

Hence:

```text
ancestor(8,0) = 8
ancestor(8,1) = 3
ancestor(8,2) = 1
ancestor(8,3) = 0
ancestor(8,4) = -1
```

### 2.1. Complexity

A single query takes `O(k)` parent steps when the k-th ancestor exists, or at most `O(depth[v]+1)` if we stop once stepping past the root. With q queries on a path tree of length n, the naive approach can take up to `O(qn)`.

For example, on a path tree of 100,000 vertices with 100,000 queries for the 80,000-th ancestor: stepping one by one performs billions of array reads, which is too slow.

### 2.2. When Is the Naive Approach Still Reasonable?

If there are only a few queries with small k, walking parent links is very easy to write and needs no large table. Binary lifting has higher preprocessing and memory cost, so it pays off specifically when:

- The tree/forest **rarely changes**.
- There are **many queries**.
- k can be very large.
- Additional operations like LCA, distance, or path sum/min are needed.

Do not blindly allocate O(n log n) memory if a problem only asks a single k=1 lookup.

---

## 3. Doubling Idea: From 1 Step to 2, 4, 8, ...

Instead of storing only the direct parent, we store **power-of-two jumps**.

Define:

\[
up[j][v]=\text{ancestor of }v\text{ at distance }2^j\text{ edges}.
\]

Levels:

| j | Jump Length | Meaning of `up[j][v]` |
| ---: | ---: | --- |
| 0 | 1 | Direct parent |
| 1 | 2 | Parent of parent |
| 2 | 4 | Ancestor 4 edges up |
| 3 | 8 | Ancestor 8 edges up |
| 4 | 16 | Ancestor 16 edges up |
| j | `2^j` | Ancestor `2^j` edges up |

If that ancestor does not exist, store `-1`.

### 3.1. Base Case

Level 0 is simply the parent array:

\[
\boxed{up[0][v]=parent[v].}
\]

For a root r, `up[0][r]=-1`.

### 3.2. Dynamic Programming Recurrence

To jump `2^j` steps, perform **two jumps of `2^{j-1}` steps**:

\[
\boxed{
up[j][v]
=up[j-1]\bigl[up[j-1][v]\bigr].
}
\]

Apply the right-hand side only when `up[j-1][v]\ne-1`. If the first step does not exist, then:

\[
up[j][v]=-1.
\]

Pseudocode:

```text
for v = 0..n-1:
    up[0][v] = parent[v]

for j = 1..LOG-1:
    for v = 0..n-1:
        mid = up[j-1][v]
        if mid == -1:
            up[j][v] = -1
        else:
            up[j][v] = up[j-1][mid]
```

Never read `up[j-1][-1]`. The value `-1` is a **sentinel**, not an array index.

### 3.3. Why Is the Recurrence Correct?

Proof by induction on j:

- j=0: `up[0][v]` is the direct parent, accurately 1 step.
- Assume `up[j-1][v]` is the ancestor `2^{j-1}` steps away.
- If the intermediate ancestor `mid` exists, jumping another `2^{j-1}` steps from `mid` reaches the ancestor at distance:

\[
2^{j-1}+2^{j-1}=2^j
\]

steps from v.

If `mid` does not exist, no farther ancestor can exist. Therefore the recurrence holds for all j.

This is the core mechanism of **binary lifting**: using shorter jumps to precompute longer jumps.

---

## 4. Jump Table on the 13-Vertex Forest

We use a fixed forest with the parent array:

```text
Index:   0   1  2  3  4  5  6  7  8  9 10 11 12
Parent: -1   0  0  1  1  2  2  3  3  5  6 -1 11
```

Tree diagram:

```text
                 0                 11
              /     \               |
             1       2             12
           /  \    /   \
          3    4  5     6
         / \      |     |
        7   8     9    10
```

Path upward from vertex 8 to the root:

```text
8 -> 3 -> 1 -> 0 -> -1
```

Table by j for the vertices:

| v | `depth[v]` | `up[0][v]` (1) | `up[1][v]` (2) | `up[2][v]` (4) |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | -1 | -1 | -1 |
| 1 | 1 | 0 | -1 | -1 |
| 2 | 1 | 0 | -1 | -1 |
| 3 | 2 | 1 | 0 | -1 |
| 4 | 2 | 1 | 0 | -1 |
| 5 | 2 | 2 | 0 | -1 |
| 6 | 2 | 2 | 0 | -1 |
| 7 | 3 | 3 | 1 | -1 |
| 8 | 3 | 3 | 1 | -1 |
| 9 | 3 | 5 | 2 | -1 |
| 10 | 3 | 6 | 2 | -1 |
| 11 | 0 | -1 | -1 | -1 |
| 12 | 1 | 11 | -1 | -1 |

The deepest vertex has depth only 3, so all `up[2][v]` (4-edge jumps) are `-1`. We can still **allocate this level**; it is cleaner to size the table from the number of vertices rather than actual depth.

### 4.1. Hand-Computing Table Entries

For v=8:

\[
up[0][8]=parent[8]=3,
\]

\[
up[1][8]=up[0][up[0][8]]
=up[0][3]=1,
\]

\[
up[2][8]=up[1][up[1][8]]
=up[1][1]=-1.
\]

For v=9:

\[
up[0][9]=5,\quad
up[1][9]=parent[5]=2.
\]

For v=12 in the tree rooted at 11:

\[
up[0][12]=11,\quad up[1][12]=-1.
\]

Note specifically that `up[1][9]=2`, **not 0**: level j=1 means **2 edges**, whereas reaching 0 from 9 takes 3 edges.

---

## 5. How to Choose the Number of Levels `LOG`?

With n vertices, a rooted tree has depth at most n−1. The farthest ancestor from any vertex is at most n−1 edges away.

We need enough bits to represent every valid k (≤n−1). An easy-to-implement choice is:

```text
LOG = 1
while 2^LOG <= n:
    LOG++
```

The table has levels `0..LOG-1`.

Examples:

- n=1: LOG=1, level j=0.
- n=2: LOG=2, levels j=0,1 (one extra level causes no harm).
- n=13: LOG=4, levels j=0,1,2,3.
- n=100000: LOG=17, levels j=0 to 16 (since `2^{16}=65536`, `2^{17}=131072`).

Some implementations use `LOG=ceil(log2(n))+1` to leave an extra level. Any formula is valid as long as the table has enough bits and never indexes out of bounds.

### 5.1. Do Not Shift `int` Bits Carelessly

In Java, `1<<j` uses `int`. For large j, the result can overflow the sign bit or shift behavior may not match the intended power of two.

Use:

```java
long step = 1L << j;
```

and keep j in a reasonable range. Since Java array sizes are nonnegative `int` values, `LOG` normally does not exceed ~31; `1L<<LOG` is safe within this range.

In the sample program, the condition determining the number of levels is:

```java
int levels = 1;
while ((1L << levels) <= n) {
    levels++;
}
```

For n=0, one level is still allocated, though the table has **0 columns** and no vertex queries are permitted; this keeps the empty-forest API clean.

### 5.2. `LOG` Is Not the Maximum Number of Jumps Allowed

Having `LOG=4` does not mean you can jump at most 4 edges. It means you have **jump sizes 1, 2, 4, 8**; combining them handles larger k, such as `13=8+4+1`, whenever the tree is deep enough.

---

## 6. Querying the k-th Ancestor via Bits of k

Every nonnegative integer k has a unique binary representation as a sum of powers of 2:

\[
k=\sum_{j\ge0}b_j2^j,\quad b_j\in\{0,1\}.
\]

If bit j of k is 1, we execute a jump of size `2^j` via `up[j][v]`.

### 6.1. Pseudocode

```text
kthAncestor(v,k):
    if v outside [0,n): report error
    if k < 0: report error
    if k > depth[v]: return -1

    bit = 0
    while k > 0:
        if (k & 1) == 1:
            v = up[bit][v]

        k = k >> 1
        bit++

    return v
```

The check `k>depth[v]` ensures we never access bits beyond the table and never try to jump past the root.

### 6.2. Example with k=3

`3` in binary is `11₂`:

\[
3=2^1+2^0.
\]

To query `ancestor(8,3)`:

1. Bit 0 is 1: jump 1 edge from 8 to 3.
2. Bit 1 is 1: jump 2 edges from 3 to 0.
3. Result: 0.

Equivalently along the parent path:

```text
8 -> 3 -> 1 -> 0
  1 step   2 steps from 3
```

### 6.3. Example with k=13

`13=8+4+1=1101₂`. On a sufficiently deep tree, we:

- Jump `2^0=1` edge.
- Jump `2^2=4` edges.
- Jump `2^3=8` edges.

Total is 13 edges; table lookups total only **3**, instead of 13 parent reads. The order in which the jumps are applied does not affect the final ancestor because every jump moves along the unique parent path.

### 6.4. Results for Vertex 8

```text
ancestor(8,0) = 8
ancestor(8,1) = 3
ancestor(8,2) = 1
ancestor(8,3) = 0
ancestor(8,4) = -1
```

Vertex 8 has depth 3; k=4 exceeds depth, so `-1` is returned immediately without reading the table.

### 6.5. Very Large k Queries

Some problems give k up to `10^18` or as a `long`, while the tree has only 100,000 vertices. You do not need to build the table up to bit 60 if the query is **ancestors in a finite tree**:

\[
k>depth[v]\Longrightarrow -1.
\]

Thus you can reject overly large k **before processing bits**, keeping the table height dependent only on n, not on the maximum query value of k.

If the problem has no depth or deals with a **functional graph** with cycles, you must not apply this shortcut: following “parent” links can cycle forever. That is a different problem and may require jump levels up to 60 bits.

---

## 7. Building `parent`, `depth`, and `up` Non-Recursively

If the input already provides a valid `parent[]` array, use it to build the **children** lists of each vertex:

```text
for v in [0,n):
    if parent[v] != -1:
        children[parent[v]].add(v)
```

Then run BFS from **all roots** to compute depths and identify which tree each vertex belongs to.

### 7.1. Computing Depth with BFS

```text
queue = empty

for v = 0..n-1:
    if parent[v] == -1:
        depth[v] = 0
        componentRoot[v] = v
        queue.pushBack(v)

while queue not empty:
    v = queue.popFront()

    for child in children[v]:
        depth[child] = depth[v] + 1
        componentRoot[child] = componentRoot[v]
        queue.pushBack(child)
```

In a **valid parent forest**, each vertex appears exactly once in one child list (except roots). BFS starting from all roots reaches **every vertex** exactly once.

### 7.2. Detecting Cycles in Parent Input

Input must satisfy:

- Each `parent[v]` is either `-1` or a valid vertex ID `0..n−1`.
- Never `parent[v]=v`.
- Every parent chain eventually reaches a root `-1`; no cycles.

When **each vertex has at most one parent**, no vertex on a cycle can ever reach a root by following parent links. Therefore, after BFS from all roots, if the number of visited vertices is **less than n**, the input contains one or more parent cycles (once parent bounds have been checked).

Invalid example:

```text
parent = [1,2,0]
```

Here:

```text
0 -> parent 1 -> parent 2 -> parent 0
```

There is no root. BFS from roots visits zero vertices, so it must be **rejected** rather than building an `up` table and treating it as a tree.

### 7.3. Why Avoid Recursive DFS When Computing Depth?

If a tree is a path of 200,000 vertices, recursive DFS descending along it can trigger `StackOverflowError` on the JVM due to thread stack limits.

BFS with `ArrayDeque<Integer>` or DFS with an explicit stack avoids call-stack depth dependence. Total time to build child lists and depths is `O(n)` for valid parent inputs.

### 7.4. From Undirected Adjacency to `parent`

If a problem gives n vertices and n−1 undirected edges, you must:

1. Verify the graph is truly connected and acyclic (or a forest as specified).
2. Choose a root r.
3. Run BFS/DFS from r, setting `parent[r]=-1` and `parent[child]=v` only when `child` is unvisited.
4. Compute depths and build the `up` table.

Do not confuse a vertex's neighbor list with its **parent** list: in an undirected tree, each edge is stored in both directions; a neighbor may be a child **or** the parent depending on the root.

---

## 8. Java 17+ — Full Implementation with Deterministic Output

The following example takes a **parent array of a rooted forest**. It:

1. Validates against invalid parent IDs, self-parents, and cycles.
2. Builds child lists, runs BFS from every root to compute depths and component roots.
3. Computes `up[j][v]` via doubling.
4. Answers `kthAncestor(v,k)` with `long k`; k=0 returns v, and k exceeding depth returns `-1`.
5. Supports `lca(a,b)` and edge distance `distanceEdges(a,b)`.
6. Allows inspecting a table entry with `powerAncestor(v,j)`.
7. Returns array copies when printing/exposing getters so callers cannot accidentally mutate internal state.

File: **`BinaryLiftingAncestorsDemo.java`**.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BinaryLiftingAncestorsDemo {

    public static final class ForestIndex {
        private final int n;
        private final int levels;
        private final int[] parent;
        private final int[] depth;
        private final int[] componentRoot;
        private final int[][] up;

        public ForestIndex(int[] parentInput) {
            Objects.requireNonNull(parentInput, "parentInput");

            this.parent = parentInput.clone();
            this.n = parent.length;

            List<List<Integer>> children = new ArrayList<>(n);
            for (int v = 0; v < n; v++) {
                children.add(new ArrayList<>());
            }

            // Each vertex has one parent or -1 as a root.
            for (int v = 0; v < n; v++) {
                int p = parent[v];
                if (p < -1 || p >= n || p == v) {
                    throw new IllegalArgumentException(
                            "invalid parent of vertex " + v);
                }

                if (p != -1) {
                    children.get(p).add(v);
                }
            }

            int levelCount = 1;
            while ((1L << levelCount) <= n) {
                levelCount++;
            }
            this.levels = levelCount;

            up = new int[levels][n];
            for (int[] row : up) {
                Arrays.fill(row, -1);
            }

            depth = new int[n];
            componentRoot = new int[n];
            Arrays.fill(componentRoot, -1);

            ArrayDeque<Integer> queue = new ArrayDeque<>();

            // Start BFS from every root of the forest.
            for (int v = 0; v < n; v++) {
                if (parent[v] == -1) {
                    componentRoot[v] = v;
                    queue.addLast(v);
                }
            }

            int reached = 0;

            while (!queue.isEmpty()) {
                int v = queue.removeFirst();
                reached++;

                up[0][v] = parent[v];

                for (int child : children.get(v)) {
                    depth[child] = depth[v] + 1;
                    componentRoot[child] = componentRoot[v];
                    queue.addLast(child);
                }
            }

            // A component without a root contains a
            // parent cycle and cannot be a rooted tree.
            if (reached != n) {
                throw new IllegalArgumentException(
                        "parent relation contains a cycle");
            }

            // Doubling: 2^j = 2^(j-1) + 2^(j-1).
            for (int j = 1; j < levels; j++) {
                for (int v = 0; v < n; v++) {
                    int mid = up[j - 1][v];

                    up[j][v] = (mid == -1)
                            ? -1
                            : up[j - 1][mid];
                }
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "vertex out of range: " + v);
            }
        }

        public int size() {
            return n;
        }

        public int levels() {
            return levels;
        }

        public int[] parents() {
            return parent.clone();
        }

        public int[] depths() {
            return depth.clone();
        }

        public int[] componentRoots() {
            return componentRoot.clone();
        }

        // For inspection: ancestor at distance 2^power.
        public int powerAncestor(int v, int power) {
            checkVertex(v);
            if (power < 0) {
                throw new IllegalArgumentException(
                        "negative power");
            }
            if (power >= levels) {
                return -1;
            }
            return up[power][v];
        }

        // 0th ancestor = the vertex itself.
        public int kthAncestor(int v, long k) {
            checkVertex(v);

            if (k < 0) {
                throw new IllegalArgumentException(
                        "negative ancestor count");
            }

            // Also avoids accessing bits beyond the table.
            if (k > depth[v]) {
                return -1;
            }

            int bit = 0;

            while (k != 0) {
                if ((k & 1L) != 0L) {
                    v = up[bit][v];
                }

                k >>>= 1;
                bit++;
            }

            return v;
        }

        // Lowest common ancestor in the same rooted tree.
        // Returns -1 for vertices in different trees.
        public int lca(int a, int b) {
            checkVertex(a);
            checkVertex(b);

            if (componentRoot[a] != componentRoot[b]) {
                return -1;
            }

            if (depth[a] < depth[b]) {
                int temp = a;
                a = b;
                b = temp;
            }

            a = kthAncestor(a, depth[a] - depth[b]);

            if (a == b) {
                return a;
            }

            for (int j = levels - 1; j >= 0; j--) {
                if (up[j][a] != up[j][b]) {
                    a = up[j][a];
                    b = up[j][b];
                }
            }

            return up[0][a];
        }

        // Distance measured in number of edges.
        // -1 when vertices are in different trees.
        public long distanceEdges(int a, int b) {
            int c = lca(a, b);

            if (c == -1) {
                return -1L;
            }

            return (long) depth[a] + depth[b]
                    - 2L * depth[c];
        }
    }

    public static void main(String[] args) {
        // First tree rooted at 0, second tree rooted at 11.
        int[] parent = {
                -1, 0, 0, 1, 1, 2, 2,
                 3, 3, 5, 6, -1, 11
        };

        ForestIndex index = new ForestIndex(parent);

        System.out.println(
                "Parents: " + Arrays.toString(index.parents()));
        System.out.println(
                "Depths: " + Arrays.toString(index.depths()));
        System.out.println(
                "Component roots: "
                        + Arrays.toString(index.componentRoots()));
        System.out.println(
                "Table levels: " + index.levels());

        System.out.println(
                "up[0][8]: " + index.powerAncestor(8, 0));
        System.out.println(
                "up[1][8]: " + index.powerAncestor(8, 1));
        System.out.println(
                "up[2][8]: " + index.powerAncestor(8, 2));

        for (int k = 0; k <= 4; k++) {
            System.out.println(
                    "ancestor(8," + k + "): "
                            + index.kthAncestor(8, k));
        }

        System.out.println(
                "ancestor(9,2): "
                        + index.kthAncestor(9, 2));
        System.out.println(
                "ancestor(12,1): "
                        + index.kthAncestor(12, 1));
        System.out.println(
                "ancestor(12,2): "
                        + index.kthAncestor(12, 2));
        System.out.println(
                "ancestor(8,1000000000000): "
                        + index.kthAncestor(8, 1_000_000_000_000L));

        System.out.println(
                "lca(7,8): " + index.lca(7, 8));
        System.out.println(
                "lca(7,4): " + index.lca(7, 4));
        System.out.println(
                "lca(9,10): " + index.lca(9, 10));
        System.out.println(
                "lca(7,10): " + index.lca(7, 10));
        System.out.println(
                "lca(8,12): " + index.lca(8, 12));
        System.out.println(
                "lca(5,9): " + index.lca(5, 9));
        System.out.println(
                "lca(11,12): " + index.lca(11, 12));

        System.out.println(
                "distance(7,10): "
                        + index.distanceEdges(7, 10));
        System.out.println(
                "distance(8,12): "
                        + index.distanceEdges(8, 12));

        ForestIndex empty = new ForestIndex(new int[0]);
        System.out.println(
                "Empty forest size: " + empty.size());

        boolean cycleRejected = false;
        try {
            new ForestIndex(new int[] {1, 2, 0});
        } catch (IllegalArgumentException ex) {
            cycleRejected = true;
        }
        System.out.println(
                "Cycle rejected: " + cycleRejected);

        boolean selfParentRejected = false;
        try {
            new ForestIndex(new int[] {0});
        } catch (IllegalArgumentException ex) {
            selfParentRejected = true;
        }
        System.out.println(
                "Self-parent rejected: " + selfParentRejected);
    }
}
```

Compile and run on **JDK 17 or later**:

```bash
javac BinaryLiftingAncestorsDemo.java
java BinaryLiftingAncestorsDemo
```

**Exact output:**

```text
Parents: [-1, 0, 0, 1, 1, 2, 2, 3, 3, 5, 6, -1, 11]
Depths: [0, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 0, 1]
Component roots: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 11, 11]
Table levels: 4
up[0][8]: 3
up[1][8]: 1
up[2][8]: -1
ancestor(8,0): 8
ancestor(8,1): 3
ancestor(8,2): 1
ancestor(8,3): 0
ancestor(8,4): -1
ancestor(9,2): 2
ancestor(12,1): 11
ancestor(12,2): -1
ancestor(8,1000000000000): -1
lca(7,8): 3
lca(7,4): 1
lca(9,10): 2
lca(7,10): 0
lca(8,12): -1
lca(5,9): 5
lca(11,12): 11
distance(7,10): 6
distance(8,12): -1
Empty forest size: 0
Cycle rejected: true
Self-parent rejected: true
```

### 8.1. Explanation of Results

- `componentRoot[0..10]=0` because those vertices belong to the tree rooted at 0; `componentRoot[11]=componentRoot[12]=11` belong to the other tree.
- `up[0][8]=3` is the direct parent; `up[1][8]=1` is two edges up; `up[2][8]=-1` because no ancestor exists 4 edges up.
- Vertex 8 has depth 3, so both its 4-th and `10^{12}`-th ancestors do not exist.
- `lca(7,8)=3` because 7 and 8 share parent 3.
- `lca(9,10)=2` because the paths from 9 and 10 toward the root meet at 2.
- `lca(7,10)=0` because the two large branches share only root 0.
- `lca(8,12)=-1` because 8 and 12 belong to different trees.
- `distanceEdges(7,10)=6` because the path 7→3→1→0→2→6→10 has 6 edges.
- Input `[1,2,0]` forms a parent cycle and is rejected. Input `[0]` has a self-parent and is also rejected.

### 8.2. Why Avoid Recursion When Building the Table?

The constructor builds `children` lists, puts all roots into `ArrayDeque`, and runs BFS to all vertices. The depth of a path tree can be huge, yet it **creates no long recursive call chain**.

For each vertex, `parent[v]` is already bounds-checked. If any vertices remain unvisited after BFS from all roots, the parent relation is not a valid forest; the constructor rejects it before using the table.

### 8.3. Why Clone Arrays?

The constructor clones `parentInput`, preventing callers from mutating the parent array after the `up` table is built. Getters `parents()`, `depths()`, and `componentRoots()` also return clones rather than exposing internal arrays for external modification.

The `up` table is built once and used across many queries. If the tree changes, you must **rebuild** or use a dynamic tree structure; never mutate `parent[]` after preprocessing and expect the old table to stay valid.

### 8.4. Why Use `long` for k?

A query may supply a huge k exceeding `Integer.MAX_VALUE`. The code accepts `long` to represent such values; thanks to checking `k>depth[v]`, out-of-depth queries return `-1` immediately without needing dozens of table levels.

`k<0` does not mean “go downward” and is rejected because the specification of `kthAncestor` accepts only **nonnegative** step counts.

### 8.5. Why Does BFS Counting `reached` Detect Parent Cycles?

Each vertex has **at most one parent**. If every parent chain terminates at a vertex with `parent=-1`, then BFS from the roots across child lists visits every vertex once.

If there is a parent cycle, vertices on the cycle cannot have a parent chain ending at a root. Hence they cannot belong to any subtree grown from a root, making `reached<n`. This check is exact for the parent-array model once out-of-range parents and self-parents are excluded.

### 8.6. LCA and Distance Are Only Extensions

The main focus of this lesson is **k-th ancestor via binary lifting**. The `lca` and `distanceEdges` methods are included to illustrate how the same jump table answers other tree queries **without reprocessing**. LCA is explained in detail in the next section.

---

## 9. Lowest Common Ancestor (LCA) via Binary Lifting

**LCA(a,b)** is the **deepest** vertex that is an ancestor of both a and b in the same rooted tree. If the two vertices lie in different trees, no LCA exists.

Examples:

```text
lca(7,8) = 3
lca(7,4) = 1
lca(9,10) = 2
lca(7,10) = 0
lca(8,12) = -1
```

If one vertex is an ancestor of the other, the LCA is **that ancestor vertex**, e.g., `lca(5,9)=5`.

### 9.1. Step 1: Check Same Tree

In a forest, if:

```text
componentRoot[a] != componentRoot[b]
```

return `-1`. Do not lift both vertices past their roots and treat two `-1` values as a real common ancestor.

### 9.2. Step 2: Equalize Depths

Assume `depth[a]≥depth[b]`; otherwise swap a and b.

Lift a by:

\[
depth[a]-depth[b]
\]

edges using `kthAncestor` itself. After this step, both vertices have **the same depth**.

If they become the same vertex, that vertex is the LCA and can be returned immediately.

### 9.3. Step 3: Simultaneous Lifting from Largest Bit to Smallest

When both vertices are at the same depth and still distinct:

```text
for j = LOG-1 down to 0:
    if up[j][a] != up[j][b]:
        a = up[j][a]
        b = up[j][b]

return up[0][a]
```

Intuition: at each level from largest to smallest, try lifting **both vertices** by `2^j` steps. Only lift if their jumped ancestors **still differ**, meaning we have not reached or passed the LCA. Once no jump keeps them distinct, they sit immediately below the LCA; their common parent is the answer.

### 9.4. Why Doesn't This Overshoot the LCA?

After equalizing depths, the two vertices are in the **same tree** at the same depth. If a simultaneous jump to equal depth makes them collide, we have reached **some common ancestor**; we must not jump that far when looking for the **lowest** common ancestor.

When `up[j][a]!=up[j][b]`, the jump keeps the two vertices distinct; since they share depth and tree, that jump cannot overshoot the lowest common ancestor. Decreasing j locates the highest pair of distinct ancestors immediately beneath the LCA.

### 9.5. LCA Complexity

- Component-root check: `O(1)`.
- Depth lifting: `O(log n)`.
- Decreasing j loop: `O(log n)`.

Total time per LCA query is:

\[
\boxed{O(\log n)}
\]

after O(n log n) preprocessing of the `up` table.

### 9.6. LCA of a Vertex with Itself

Under the convention that **a vertex is an ancestor of itself**:

```text
lca(v,v) = v
```

If you need a “**strict** common ancestor” (excluding the vertex itself), the problem has changed the definition; the result could be v's parent or another convention.

---

## 10. Edge-Count Distance from LCA

In a tree without edge weights, there is a unique simple path between u and v. That path goes up from u to the LCA and then down to v.

If `c=lca(u,v)`, then:

\[
\operatorname{distanceEdges}(u,v)
=depth[u]+depth[v]-2\cdot depth[c].
\]

Example `u=7`, `v=10`:

```text
7 -> 3 -> 1 -> 0 -> 2 -> 6 -> 10
```

The path has 6 edges, and `depth[7]=3`, `depth[10]=3`, `depth[0]=0`:

\[
3+3-2\cdot0=6.
\]

If the two vertices lie in different trees, there is no path in the forest; the Java example returns `-1`.

### 10.1. Weighted Distance Differs from Edge-Count Distance

If edges carry varying weights, the depth expression above **only counts edges**, not total weight.

For weighted distance, you can compute `sumFromRoot[v]` — the sum of weights along the path from the root to v — and then:

\[
dist_w(u,v)
=sumFromRoot[u]+sumFromRoot[v]-2sumFromRoot[lca(u,v)].
\]

Watch for overflow when summing weights, and apply only within the **same tree** with unique simple paths. This is an extension of the rooted tree model; `depth[]` ordinarily remains edge count so binary lifting can equalize levels.

---

## 11. Proof of Correctness for k-th Ancestor Queries

### 11.1. Jump Table Invariant

After preprocessing, for all j and v:

\[
up[j][v]=ancestor(v,2^j)
\]

when that ancestor exists, and `-1` otherwise. Proved by induction in Section 3.

### 11.2. Bit-Loop Invariant

Let the initial k be K. After processing low bits 0 through j−1, the current vertex v is the ancestor of the queried vertex at distance:

\[
\sum_{i=0}^{j-1}b_i2^i
\]

edges.

- Initially, no bits have been processed, the sum is 0, and v is the input vertex itself.
- If bit j=0, we do not jump; total edges traversed stays unchanged.
- If bit j=1, reading `up[j][v]` moves up exactly `2^j` more edges by the table invariant.
- Once all bits of k are processed, the total edges jumped equals K.

Since we already checked `K≤depth[v_{\mathrm{original}}]`, the target ancestor definitely lies on the path from that vertex to the root, so every jump during the query exists and never reads `-1`.

The returned vertex is therefore the **K-th ancestor**.

### 11.3. When k Exceeds Depth

If `K>depth[v]`, the path from v to the root has only `depth[v]` edges. No ancestor exists beyond the root in the tree, so returning `-1` is exact.

This check also filters out huge k upfront, avoiding a 60-bit jump table when the graph has only n vertices.

### 11.4. Termination

The bit loop executes `k >>>= 1` on a nonnegative `long`. After finitely many steps, k reaches 0. When k≤n−1, the step count is at most `O(log n)`.

### 11.5. Correctness on Forests

The `up` table uses only **parent edges within each tree**; no parent edge connects two different roots. Thus an ancestor query on v can never leave the tree rooted at `componentRoot[v]`. LCA likewise returns a vertex only when both vertices share the same component root.

---

## 12. Detailed Complexity Analysis

Let n be the number of vertices and q the number of queries.

### 12.1. Preprocessing

- Copy `parent`: `O(n)`.
- Validate parent IDs and build `children`: `O(n)`.
- BFS across all trees: `O(n)` (each vertex has at most one parent, so total child edges equal `n-c` for c roots).
- Compute `LOG`: `O(log n)`.
- The `up` table has n columns and `LOG` rows, each cell computed in O(1): `O(n log n)`.

Thus:

\[
\boxed{T_{\text{preprocess}}=O(n\log n)}
\]

for n≥2. The exact bound for all n can be written `O(n(1+\log n))` depending on how `log n` is treated at n=1.

### 12.2. Single k-th Ancestor Query

- Check vertex, negative k, `k>depth`: `O(1)`.
- If k=0, return immediately: `O(1)`.
- If k is valid, loop iterations equal the number of bits inspected: `O(1+\log k)`; each bit reads at most one table cell.
- Since `k≤depth[v]<n`, the upper bound is `O(log n)`.

Hence:

\[
\boxed{T_{\text{query}}=O(\log n)}
\]

in the worst case, and `O(1)` for k=0 or k exceeding depth when checked early.

### 12.3. Multiple Queries

With q independent queries on an unchanging forest:

\[
\boxed{O(n\log n+q\log n)}
\]

total time, excluding input/output parsing.

Compared to walking parent links one by one, which can take `O(qn)` in the worst case, binary lifting wins whenever q is large and many k are long.

### 12.4. Memory

- `up` table: `n\times LOG=O(n\log n)` integers.
- `parent`, `depth`, `componentRoot`: `O(n)`.
- Child lists: `O(n)` edge elements and lists.
- BFS queue: at most `O(n)`.
- Each query uses O(1) extra variables beyond the table.

Total:

\[
\boxed{O(n\log n)}
\]

auxiliary memory for the binary lifting index; if the input is `parent[]`, the entire structure uses the same order.

### 12.5. Practical RAM Estimate

An `int[LOG][n]` table in Java uses roughly `4n\cdot LOG` bytes **just for the `int` payloads**, excluding array headers, auxiliary arrays, child lists, queue, and runtime overhead.

For n=100,000, LOG≈17:

\[
100000\times17\times4=6{,}800{,}000\text{ bytes}
\]

about **6.5 MiB** for the `up` table elements. Actual RAM is higher due to auxiliary objects, especially an `ArrayList` per vertex in this readable version.

If n is in the millions, calculate memory beforehand; you can use flat arrays, CSR, or more compact preprocessing to save overhead.

---

## 13. Common Mistakes When Building the Table

### 13.1. Confusing Index j with Step Count

`up[3][v]` does not mean the **3rd** ancestor. It is the ancestor at distance:

\[
2^3=8
\]

edges.

The 3rd ancestor must jump `3=2+1`, combining levels j=1 and j=0.

### 13.2. Wrong Loop Order for j

You cannot compute `up[j][v]` before `up[j-1][*]` are ready. You must iterate **j increasing** from 1 to LOG−1.

Iterating v in any order **within the same j** is valid because every cell at level j depends only on the completed level j−1.

### 13.3. Forgetting to Check Sentinel `-1`

Writing:

```java
up[j][v] = up[j - 1][up[j - 1][v]];
```

will index an array at `-1` if v lacks a sufficiently high ancestor. Split it as:

```java
int mid = up[j - 1][v];
up[j][v] = (mid == -1) ? -1 : up[j - 1][mid];
```

### 13.4. Not Allocating Enough Levels

If the table lacks the highest bit of a valid k, the code may return the wrong answer or read out of bounds. Choose `LOG` from n or from maximum depth after preprocessing.

### 13.5. k Larger Than Depth

For v at depth 3, `k=10^12` has no ancestor. If you only loop over bits present in a short table and ignore high bits, the code can return a bogus vertex. Checking `k>depth[v]` at the start of the query is clean and foolproof for **rooted forests**.

### 13.6. Overflowing `int` Bit Shifts

Using `1<<j` for large j can produce negative numbers or wrap. Use `1L<<j` when computing jump lengths and never let j exceed `long`'s bit width.

### 13.7. Wrong k=0 Convention

In this lesson, `ancestor(v,0)=v`. If a program returns `parent[v]` for k=0, every query is off by one step.

### 13.8. Confusing n and n−1

An n-vertex tree has maximum depth n−1, not n; the root has depth 0. In a 5-vertex path tree, the last vertex has depth 4. The valid jump length to its root is 4; 5 steps returns `-1`.

### 13.9. Failing to Detect Parent Cycles

`parent=[1,2,0]` is not a tree or forest. Trying to climb “ancestors” on it loops endlessly and has no well-defined root; `depth` is undefined as a tree. Validate inputs.

### 13.10. Mixing Component Roots in LCA

Two vertices in **different trees** have no LCA. If code lifts both to `-1` and treats `-1` as a common root, the result is semantically wrong.

---

## 14. Extensions: Path Queries

The `up` table does not have to store only the **ancestor vertex**. When upward edges carry extra information, you can precompute corresponding **aggregates**.

### 14.1. Sum of Weights Going Up

Suppose the edge connecting v to `parent[v]` has weight `wToParent[v]`.

Define `sumUp[j][v]` as the **sum of weights** of the `2^j` upward edges from v, when that path segment exists.

Base case:

```text
sumUp[0][v] = wToParent[v] if v is not a root
```

Inductive step (when `mid` exists):

\[
sumUp[j][v]
=sumUp[j-1][v]+sumUp[j-1][mid],
\]

where `mid=up[j-1][v]`.

When querying the sum over k edges upward from v, add `sumUp[j][current]` for each set bit of k while updating `current` with `up[j][current]`.

### 14.2. Min/Max on a Path

Similarly:

\[
maxUp[j][v]
=\max(maxUp[j-1][v],maxUp[j-1][mid]).
\]

Or replace `max` with `min`. To find the **heaviest edge** on the path from u to v, first find the LCA, then take the max over the two upward segments from u and v to the LCA.

Define a clear convention for 0-edge paths: the identity for `max` is typically a very small value (such as `Long.MIN_VALUE`), though an API may need to distinguish “no edges.”

### 14.3. Requirement for Composable Aggregates

The aggregation operator must be **associative** so splitting paths into powers of 2 does not change the result:

\[
(a\star b)\star c=a\star(b\star c).
\]

Sum, min, and max are common examples. If the operator is **non-commutative**, the order in which path segments are combined matters: store directionality and compose in path order rather than arbitrarily swapping two segments.

### 14.4. Checking Ancestor Relationship

For two vertices u,v in the same tree, u is an ancestor of v **including u=v** if:

\[
depth[u]\le depth[v]
\]

and:

\[
ancestor(v,depth[v]-depth[u])=u.
\]

With the jump table, this check runs in `O(log n)`. If you already have `tin/tout` from standard DFS, ancestry can also be checked in `O(1)` after O(n) preprocessing, though the two models store different information.

### 14.5. Finding the k-th Vertex on the Path Between u and v

Knowing `c=lca(u,v)`, the edge distance between u and v is:

\[
d=depth[u]+depth[v]-2depth[c].
\]

To find the vertex exactly k edges from u along the path u→v:

- If k exceeds d or k is negative, it does not exist.
- If `k≤depth[u]-depth[c]`, it is `ancestor(u,k)`.
- Otherwise, walk up `d-k` edges from v: `ancestor(v,d-k)`.

Both cases use binary lifting in O(log n) after one O(log n) LCA call. This is a direct application of k-th ancestor queries without storing the entire path.

---

## 15. How Binary Lifting Differs from Other Tree Techniques

### 15.1. Plain BFS/DFS

BFS or DFS builds `parent` and `depth` in O(n). If you then walk parent links step by step for k-th ancestor queries, each query remains O(k). Binary lifting **trades O(n log n) extra preprocessing/memory** for O(log n) per query.

### 15.2. Euler Tour + RMQ for LCA

Another way to find LCA is building an Euler tour of the tree and applying a **range minimum query** over depths. Depending on the RMQ structure, LCA can run in O(1) or O(log n) after preprocessing.

However, if the primary query is **k-th ancestor**, the doubling table handles it directly and is usually simpler. A plain Euler tour does not answer `ancestor(v,k)` quickly without additional structures.

### 15.3. Heavy-Light Decomposition (HLD)

HLD decomposes a tree into heavy/light chains to answer path queries, typically paired with a segment tree. It excels when you need to **update edge/vertex weights** and query path sum/min/max, but it is more complex than basic binary lifting.

When a problem only asks for **k-th ancestor** or **LCA on a static tree**, binary lifting is easier to implement and prove.

### 15.4. Dynamic Trees

If parents change or edges are cut/linked between queries, the old `up` table can become **stale**. You must recompute affected parts or use a dynamic tree structure such as a link-cut tree depending on the problem.

As a special case, **only adding new leaves** to an existing forest can update the `up` levels for the new leaf from its parent in O(log n), provided enough levels are allocated and roots do not change. Changing the parent of an internal vertex, however, can affect **all of its descendants** and cannot be handled like a simple single-entry parent update.

### 15.5. Functional Graphs

A **functional graph** has each vertex pointing to exactly one next vertex, but it may contain cycles. Doubling `next[j][v]` is still useful for taking k steps along the successor map for k up to `10^18`. However:

- There is no global “depth to root `-1`” for all vertices.
- Stepping large k does not necessarily return `-1`, because walks can cycle.
- The table needs enough levels for the **bit length of maximum k**, not just n.

This is a key distinction: **binary lifting is a general binary-jumping technique**, whereas the tree k-th ancestor problem is simplified by **rooted forests and finite depth**.

---

## 16. Thorough Testing

### 16.1. Suggested Test Cases

| Input | Expected |
| --- | --- |
| Single root vertex `[-1]` | `ancestor(0,0)=0`, `ancestor(0,1)=-1` |
| 5-vertex path `[-1,0,1,2,3]` | `ancestor(4,4)=0`, k=5 returns `-1` |
| Star tree `[-1,0,0,0]` | All leaves have parent 0; 2nd ancestor nonexistent |
| Two-root forest | Queries never jump across trees; cross-tree LCA returns `-1` |
| 13-vertex graph from Section 4 | `ancestor(8,3)=0`, `lca(9,10)=2` |
| k=0 | Returns v itself |
| Very large `long` k | Returns `-1` if beyond depth |
| Negative k | Input error |
| Negative v or v≥n | Input error |
| Parent equal to `-2` | Input error |
| Parent of v points to v | Error |
| Cycle `[1,2,0]` | Error |
| Very deep path tree | Iterative preprocessing does not overflow call stack |
| Empty forest n=0 | Empty index can be constructed; vertex query errors |

### 16.2. Properties That Must Hold for Every Valid Forest

1. `ancestor(v,0)=v`.
2. `ancestor(v,1)=parent[v]`.
3. `ancestor(v,depth[v])=componentRoot[v]`.
4. `ancestor(v,depth[v]+1)=-1`.
5. If `a=ancestor(v,k)` exists, then `depth[a]=depth[v]-k`.
6. For nonnegative a,b whose sum does not exceed `depth[v]`:

\[
ancestor(v,a+b)
=ancestor(ancestor(v,a),b).
\]

7. For all j, if `up[j][v]` exists, its depth equals `depth[v]-2^j`.
8. If `componentRoot[u]\ne componentRoot[v]`, then `lca(u,v)=-1`.
9. If `c=lca(u,v)` exists, c is an ancestor of both u and v.
10. No common ancestor of u,v is deeper than c.
11. `distanceEdges(v,v)=0`.
12. Edge distance on a tree is symmetric:

\[
distanceEdges(u,v)=distanceEdges(v,u)
\]

when u,v are in the same tree.

### 16.3. Slow but Simple Oracle

For small n, build a reference function that **walks parent links one by one**:

```text
slowAncestor(v,k):
    repeat k times:
        if v == -1: return -1
        v = parent[v]
    return v
```

Generate many random `(v,k)` queries and compare `slowAncestor` against `kthAncestor`. Test k from 0 up to `depth[v]+3`, plus several very large `long` values.

This is an independent oracle in **computation method**, so it catches doubling recurrence bugs, bit-masking errors, or `LOG` boundary bugs.

### 16.4. Slow LCA Oracle

For two vertices in the same tree:

1. Record all ancestors of u (including u) in a set.
2. Walk up from v via parent links; the first vertex found in the set is the LCA.
3. If in different trees, return `-1`.

Compare against the jump-table `lca` for all vertex pairs on small forests. Testing all pairs for n≤20 is easy to verify and inexpensive.

### 16.5. Checking the Distance Formula

If in the same tree, collect the paths from u up to c and from v up to c and count edges. The result must equal:

`depth[u]+depth[v]-2*depth[c]`.

For long paths, use `long` in the addition/subtraction to avoid `int` overflow at extreme limits.

---

## 17. Common Pitfalls

1. **Treating the 0-th ancestor as the direct parent**, shifting every query off by one.
2. **Confusing `up[j][v]` with the j-th ancestor** instead of the `2^j`-th ancestor.
3. **Not using sentinel `-1`**, making the root point to itself and returning wrong answers when stepping past the root.
4. **Reading `up[j-1][-1]`** when the intermediate ancestor does not exist.
5. **Computing the table with j decreasing** or updating with broken level dependencies.
6. **Allocating only `floor(log2(n))` levels and missing the highest bit** of valid k.
7. **Using `int` shift `1<<j`** which overflows when j is large.
8. **Not checking `k>depth[v]`**, then reading past the table or returning a spurious ancestor.
9. **Using `int` for k** when inputs can reach `10^12` or `10^18`.
10. **Confusing vertex-count depth with edge-count depth** from the root to v.
11. **Assuming `parent[v]` is always valid**, failing to check negative or out-of-range IDs.
12. **Accepting `parent[v]=v`** or a parent cycle, which is not a rooted forest.
13. **Failing to handle multi-root forests**, returning a bogus LCA across two trees.
14. **Using `parent[]` from an undirected graph before choosing a root**, leaving parent direction undefined.
15. **Using recursive DFS to preprocess very long path trees**, triggering `StackOverflowError`.
16. **Mixing 0-based and 1-based indices**, forgetting to convert problem IDs to array indices.
17. **Treating a multi-parent graph as a tree**, applying ancestor queries without a valid parent-selection rule.
18. **Not equalizing depths before lifting in LCA**, causing incorrect jumps.
19. **Lifting both vertices in LCA even when `up[j]` already match**, overshooting the lowest common ancestor.
20. **Not checking whether two vertices belong to the same tree in LCA**, returning `-1` as if it were a valid vertex.
21. **Calling the depth formula a weighted distance**, even though depth only counts edges.
22. **Mutating `parent` after building the table without rebuilding**, making `up` and `depth` inconsistent.
23. **Wasting O(n log n) RAM when there is only one k=1 query**, where reading `parent` directly suffices.
24. **Assuming a functional graph with cycles has finite depth to `-1`**, wrongly truncating valid large-k queries.
25. **Failing to protect internal arrays in the API**, allowing callers to mutate `depth/up` into an inconsistent state.
26. **Testing only balanced examples**, missing path trees, star trees, empty forests, and queries past the root.
27. **Confusing n with edge count when sizing `LOG`**; a forest of c trees has `n−c` edges, yet depth can still reach `n−1` in one tree.
28. **Using an O(k) parent loop inside each LCA query**, defeating the purpose of preprocessing.
29. **Failing to preserve segment order with non-commutative aggregates**, producing wrong path aggregations.
30. **Not handling the `n=0` boundary**, attempting to index `up[0][0]` when the table has zero columns.

---

## 18. Self-Check Exercises

### Exercise 1 — Concepts

What are the 0-th, 1st, and 2nd ancestors of v? If v is the root, what is its 1st ancestor?

### Exercise 2 — Path to Root

A tree has `parent[8]=3`, `parent[3]=1`, `parent[1]=0`, and `parent[0]=-1`. Compute `ancestor(8,k)` for k from 0 to 5.

### Exercise 3 — Table Formula

Write the formula for `up[j][v]` in terms of two level-(j−1) entries. Why must you check the sentinel before the second array lookup?

### Exercise 4 — Table Levels

In the 13-vertex forest from Section 4, find `up[0][9]`, `up[1][9]`, and `up[2][9]`.

### Exercise 5 — Bit Decomposition

Write 13 as a sum of powers of 2. If a vertex is deep enough, which table levels are used to query the 13-th ancestor?

### Exercise 6 — Large k

A tree has n=100,000 and `depth[v]=37`. What does `ancestor(v,10^{12})` return? Do we need to build the table up to bit 40?

### Exercise 7 — Case k=0

If k=0 and v is valid, what must the function return? Why is this a useful check for off-by-one bugs?

### Exercise 8 — Path Tree

What tree does the parent array `[-1,0,1,2,3]` form? What are the 3rd and 5th ancestors of vertex 4?

### Exercise 9 — Star Tree

With `parent=[-1,0,0,0,0]`, what is the depth of the leaves? Does any vertex have a 2nd ancestor?

### Exercise 10 — LCA in the Same Branch

On the tree in Section 4, compute `lca(7,8)`, `lca(7,4)`, and `lca(5,9)`.

### Exercise 11 — LCA in Different Branches

Compute `lca(9,10)` and `lca(7,10)` in the tree rooted at 0.

### Exercise 12 — LCA in Different Trees

In the forest rooted at 0 and 11, what is `lca(8,12)`? Why must it not return 0 or 11?

### Exercise 13 — Distance

Compute the **edge-count** distance between 7 and 10 using depth and LCA; list the path.

### Exercise 14 — Correctness

State the invariant of the `up[j][v]` table. Prove that iterating over set bits of k climbs exactly k edges.

### Exercise 15 — Complexity

With n vertices and q queries, how much time and memory do binary lifting preprocessing and q queries take? Compare with q step-by-step parent queries.

### Exercise 16 — Invalid Parent

Is `parent=[1,2,0]` a valid forest? What should a preprocessing routine do?

### Exercise 17 — Invalid ID

If n=5 but `parent[3]=8` or `parent[4]=-2`, how should it be handled? Why must we not access `children[8]`?

### Exercise 18 — Unrooted Graph

You receive an undirected edge list of a tree. Before filling the `up` table for binary lifting, what must you do?

### Exercise 19 — Lifting Two Vertices for LCA

Two vertices a,b differ in depth by 5. State the depth-equalization step. If a=b right after equalizing, what do you conclude?

### Exercise 20 — Correctness of the LCA Jump

Why must you not lift both vertices at level j when `up[j][a]==up[j][b]` in the top-down LCA loop?

### Exercise 21 — Ancestry Check

Given two vertices u,v in the same tree, write a condition using `depth` and `kthAncestor` to test whether u is an ancestor of v, allowing u=v.

### Exercise 22 — k-th Vertex on a Path

Given u,v in the same tree and c=LCA(u,v), describe how to find the vertex exactly k edges from u along the path u→v.

### Exercise 23 — Dynamic Trees

If the parent edge of an internal vertex changes after preprocessing, why is updating `parent[v]` alone insufficient? When is updating just a single leaf easier?

### Exercise 24 — Weighted Aggregate

To compute the sum of weights along k upward edges from v, what extra table besides `up` is needed? What is the doubling formula for that sum table?

### Exercise 25 — Distinguishing Functional Graphs

In a functional graph with cycles, k can be `10^{18}`. Why does the shortcut “if `k>depth` return `-1`” not apply, and which bits must the jump table cover?

### Suggested Answers

1. 0-th is v itself; 1st is the parent; 2nd is the parent of the parent. The root has no parent, so its 1st ancestor is `-1`.
2. `[8,3,1,0,-1,-1]` for k=0..5.
3. `mid=up[j-1][v]`; if `mid=-1` then `up[j][v]=-1`, else `up[j][v]=up[j-1][mid]`. Never index at `-1`.
4. `up[0][9]=5`, `up[1][9]=2`, `up[2][9]=-1`.
5. `13=8+4+1`, needing j=3,2,0; only three table jumps.
6. Returns `-1` immediately because `10^{12}>37`; no bit-40 table is needed for a rooted forest.
7. Returns v itself. Returning the parent indicates an off-by-one shift.
8. Path `0→1→2→3→4`. The 3rd ancestor of 4 is 1; the 5th is `-1`.
9. Every leaf has depth=1, root has depth=0. No vertex has a 2nd ancestor.
10. `lca(7,8)=3`, `lca(7,4)=1`, `lca(5,9)=5`.
11. `lca(9,10)=2`, `lca(7,10)=0`.
12. Returns `-1` because the two vertices are in different trees and have no common ancestor.
13. `depth[7]=3`, `depth[10]=3`, c=0, so `3+3-0=6`. Path `7→3→1→0→2→6→10`.
14. `up[j][v]` is the ancestor `2^j` edges up, or `-1`. Each set bit of k adds `2^j` steps; their sum equals k.
15. Preprocessing `O(n log n)`, q queries `O(q log n)`, memory `O(n log n)`. Naive parent stepping can take `O(qn)`.
16. Invalid: `0→1→2→0` is a cycle. Must reject input instead of treating it as a rooted tree.
17. Report invalid input before building `children`. IDs 8 and `-2` are outside valid parent values `{-1,0,...,4}`.
18. Choose a root, run BFS/DFS to build `parent` and `depth` (while validating tree/forest if unverified), then fill the `up` table.
19. Use `kthAncestor` to lift the deeper vertex by 5 edges. If they meet afterward, that vertex itself is the LCA.
20. If jumping makes them equal, we may have reached or passed the LCA; the algorithm must keep the two branches distinct immediately below the LCA and then return their common parent.
21. `depth[u]≤depth[v]` and `kthAncestor(v,depth[v]-depth[u])==u`, after confirming they are in the same tree.
22. Let `d=depth[u]+depth[v]-2depth[c]`. If k<0 or k>d, nonexistent. If `k≤depth[u]-depth[c]`, return `ancestor(u,k)`; otherwise return `ancestor(v,d-k)`.
23. `up/depth` of v and many descendants can change, requiring a rebuild or dynamic structure. Adding only a leaf with a known parent and unchanged root allows computing the leaf's `up` levels in O(log n).
24. Use `sumUp[j][v]` with `sumUp[0][v]=wToParent[v]` and `sumUp[j][v]=sumUp[j-1][v]+sumUp[j-1][mid]` when `mid` is valid.
25. In a functional graph, following the successor mapping can cycle instead of terminating at `-1`; you need enough levels to represent the maximum k, e.g., bits `0..59` for k below `2^{60}`.

---

## Summary

**Binary lifting** turns a chain of k parent steps into jumps of sizes **1,2,4,8,...**. Preprocess `up[0][v]=parent[v]` and:

\[
up[j][v]
=\begin{cases}
-1, & up[j-1][v]=-1,\\
up[j-1][up[j-1][v]], & \text{otherwise}.
\end{cases}
\]

Decompose k by bits to jump, so **a k-th ancestor query takes O(log n)** after **O(n log n)** preprocessing and **O(n log n)** table memory. In a rooted tree, `ancestor(v,0)=v`, and `k>depth[v]` must return **nonexistent**; `-1` is always a sentinel and must never be used as an array index. The same jump table also computes **LCA** and edge-count distance. Always distinguish **rooted trees/forests** from general graphs or cyclic functional graphs, and rebuild the table if parent relations change.
