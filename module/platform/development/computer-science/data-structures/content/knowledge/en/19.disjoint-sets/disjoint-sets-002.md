# The make-set, find, and union Operations

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time and space complexity to choose the right structure for each problem.  
> **Chapter:** Disjoint Sets

## Learning Objectives

After this lesson, you can:

1. Model disjoint groups of elements using the **Disjoint Set Union (DSU)** structure, also called Union-Find.
2. State the meaning and contract of the three operations **make_set**, **find**, and **union**.
3. Explain the role of the representative and why the representative is not necessarily the smallest element.
4. Compare two basic implementations: quick-find and quick-union.
5. Use **union by size/rank** to keep DSU trees shallow.
6. Use **path compression** or path halving to shorten paths during find.
7. Analyze the nearly constant amortized cost O(α(n)) of optimized DSU.
8. Implement DSU in Python and apply it to connectivity checking, cycle detection, and counting connected components.

## 1. The Problem: Groups Merging Over Time

An application manages devices. Initially each device belongs to its own group. When the system learns that two devices belong to the same network, we need to merge the two groups. After many merges, the application needs to answer quickly:

- Do two devices belong to the same group?
- Who is the representative of the group containing a device?
- If two groups are connected, does that actually create a new merged group?

We could store member lists for each group, but each merge might have to update many elements. DSU organizes data around two key operations:

- **find(x):** find the representative of the group containing x.
- **union(a, b):** merge the two groups containing a and b.

DSU is especially effective when groups only **merge together** and do not frequently split apart.

For example, initially:

~~~text
{A}  {B}  {C}  {D}  {E}  {F}
~~~

After **union(A, B)** and **union(C, D)**:

~~~text
{A, B}  {C, D}  {E}  {F}
~~~

After **union(B, C)**:

~~~text
{A, B, C, D}  {E}  {F}
~~~

The groups always form a **partition**: every element belongs to exactly one set, the sets are pairwise disjoint, and their union equals all managed elements.

## 2. Partition Model and Representatives

Suppose the set of elements is:

~~~text
U = {0, 1, 2, 3, 4, 5}
~~~

One possible partition is:

~~~text
P = {{0, 2, 5}, {1, 4}, {3}}
~~~

These three subsets:

- Are non-empty.
- Are pairwise disjoint.
- Union together to form U.

DSU represents each subset as a **rooted tree**. The root of the tree is the set's representative. Each node stores a link to its parent; the root serves as its own parent.

Example:

~~~text
       0             1          3
      / \           |
     2   5          4
~~~

Here:

- **find(2) = 0**, **find(5) = 0**.
- **find(4) = 1**.
- **find(3) = 3**.

The representative is just an identifier used to recognize elements in the same set. It is **not necessarily the smallest element**, the first element created, or an element with special business meaning.

### 2.1. DSU Invariants

With a parent array representation:

1. Every element has exactly one parent.
2. If x is a root then **parent[x] = x**.
3. Repeatedly following parent from any element must eventually reach a root.
4. Different trees share no nodes.
5. Two elements belong to the same set if and only if they share the same root.

Parent links form a forest of trees. There are no parent cycles other than the root's self-loop.

### 2.2. Why Not Use a Binary Search Tree?

DSU does not need to order elements by key. The main question is **whether two elements are in the same component**, and the main operation is merging two components. Therefore, a simple parent-child tree is sufficient; left/right ordering like a BST is unnecessary.

## 3. Three Core Operations

### 3.1. make_set(x)

Create a set containing only x:

~~~text
make_set(x):
    parent[x] = x
    size[x] = 1
~~~

After creation:

~~~text
{x}
  |
 root = x
~~~

If x has already been initialized, the API must specify clearly whether to reject it, return unchanged state, or ignore it. Do not silently reset x's parent because doing so can detach x from its existing group and break the partition.

### 3.2. find(x)

Return the representative of the set containing x:

~~~text
find(x):
    follow parent from x to root
    return root
~~~

If:

~~~text
      A
     /
    B
   /
  C
~~~

then **find(C) = A**.

Two elements a and b belong to the same set when:

~~~text
find(a) == find(b)
~~~

### 3.3. union(a, b)

Merge the two sets containing a and b:

~~~text
union(a, b):
    ra = find(a)
    rb = find(b)

    if ra == rb:
        nothing to merge
    else:
        attach one root to the other root
~~~

Only **root to root** connections are allowed. Attaching an arbitrary element as a child of another without checking representatives can corrupt the structure or create cycles.

Example:

~~~text
Before:
   A       C
  /       /
 B       D

union(B, D)

After (one possibility):
     A
    / \
   B   C
      /
     D
~~~

The result is one set containing A, B, C, D. The new representative in the example is A.

### 3.4. Checking Connectivity

We often write a helper function:

~~~python
def connected(a, b):
    return find(a) == find(b)
~~~

**connected** needs no extra state; it simply compares two representatives.

## 4. First Simple Implementation: quick-find

Quick-find stores **component[x]** as the group ID of element x. Two elements are in the same set when their group IDs are equal.

Example:

~~~text
index:      0  1  2  3  4  5
component: [0, 1, 0, 3, 1, 5]
~~~

Corresponding partition:

~~~text
{0, 2}  {1, 4}  {3}  {5}
~~~

### 4.1. Python Code

~~~python
class QuickFind:
    def __init__(self, n):
        self.component = list(range(n))

    def find(self, x):
        return self.component[x]

    def union(self, a, b):
        component_a = self.find(a)
        component_b = self.find(b)

        if component_a == component_b:
            return False

        for i in range(len(self.component)):
            if self.component[i] == component_b:
                self.component[i] = component_a

        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)
~~~

### 4.2. Quick-find Complexity

| Operation | Cost |
| --- | --- |
| Initialize n elements | O(n) |
| find | O(1) |
| connected | O(1) |
| union | O(n) |

Find is very fast because it only reads one array slot. However, union must scan the entire array to relabel one group. If there are many merges, total cost can be large.

## 5. Second Simple Implementation: quick-union

Quick-union stores **parent[x]**. A root is an element whose parent points to itself. Find follows the parent chain to the root.

~~~text
parent: [0, 0, 1, 3, 3, 4]

0 is the root of 0, 1, 2
3 is the root of 3, 4, 5
~~~

~~~text
    0             3
    |             |
    1             4
    |             |
    2             5
~~~

### 5.1. Python Code

~~~python
class QuickUnion:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        self.parent[root_b] = root_a
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)
~~~

### 5.2. Problem: Trees Can Become Skewed

If we sequentially call:

~~~python
union(1, 0)
union(2, 1)
union(3, 2)
union(4, 3)
~~~

under the rule of always attaching the second root to the first root, certain merge orders can produce a long chain:

~~~text
0
|
1
|
2
|
3
|
4
~~~

Then **find(0)** must traverse O(n) parents to reach root 4. Quick-union does not automatically keep trees shallow.

## 6. Union by Size: Attaching the Smaller Tree to the Larger Tree

To avoid creating unnecessarily tall trees, we store the size of each set at its root:

~~~text
size[root] = number of elements in the tree with that root
~~~

When merging two sets:

1. Find the roots of a and b.
2. If they share the same root, return unchanged.
3. Compare the sizes of the two roots.
4. Attach the root of the smaller tree to the root of the larger tree.
5. Add the sizes at the new root.

Example:

~~~text
Tree A has 2 nodes:       Tree B has 4 nodes:

    A                     D
   /                     / \
  B                     E   F
                       |
                       G
~~~

Attach root A to root D. The new height might increase by one level in this merge, but the rule of attaching the smaller tree to the larger tree ensures that every time a node's depth increases, the size of its component at least doubles.

### 6.1. Python Code

~~~python
class DisjointSet:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def find(self, x):
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        return self.size[self.find(x)]
~~~

### 6.2. Why Does Union by Size Bound Height to O(log n)?

Consider a node x. The depth of x increases only when **the root of the tree containing x** is attached under another root.

At that moment, the tree it gets attached to has size at least as large as the old tree, because we always attach the smaller tree to the larger tree. The size of the component containing x after the depth increase therefore at least doubles:

~~~text
new_size >= 2 * old_size
~~~

Initially each tree has at least 1 node. After k depth increases:

~~~text
2^k <= n
~~~

Which implies:

~~~text
k <= log2(n)
~~~

Thus the height of every DSU tree maintained by union by size is O(log n), even without path compression.

### 6.3. Only Size at the Root Is Meaningful

After the smaller tree's root is attached to the larger tree:

- **size[larger_root]** is updated.
- **size[smaller_root]** is no longer used to decide unions.
- When needing the size of x's set, you must look up **size[find(x)]**.

Do not read **size[x]** directly if x is not a root.

## 7. Union by Rank: Attaching the Lower-Rank Tree to the Higher-Rank Tree

Another balancing approach stores **rank** instead of size.

Rank is an upper bound on tree height maintained by the union by rank rule. With path compression, actual height may decrease while rank does not need to decrease:

- Each new node is a root with rank 0.
- When two roots have different ranks, attach the lower-rank root to the higher-rank root.
- When two roots have equal ranks, choose one root as the parent and increment that root's rank by 1.

~~~python
class DisjointSetByRank:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x):
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a

        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1

        self.components -= 1
        return True
~~~

### 7.1. Why Does Rank Only Increase When Two Ranks Are Equal?

If a rank-2 tree is attached to a rank-5 tree, the larger tree's height does not increase: it already has a longer path. The bound rank 5 remains sufficient.

If two rank-3 trees are attached, the longest path can increase by one level. We increment the new root's rank to 4 to maintain the bound.

### 7.2. Component Size and Rank Differ

| Property | Size | Rank |
| --- | --- | --- |
| Meaning | Number of nodes in the component | Structural bound built from merging equal-rank trees |
| Update | Add sizes on successful union | Increment by 1 only when two roots have equal rank |
| Needed at non-roots? | Value is no longer used for merging | Value is no longer used for merging |
| Purpose | Attach smaller tree to larger tree | Attach lower-rank tree to higher-rank tree |

Both union by size and union by rank guarantee O(log n) height when used without path compression.

## 8. Path Compression: Compressing Paths in find

Union by size/rank prevents trees from getting too tall, yet each find still walks from x up to the root. **Path compression** shortens paths by making nodes along the path point directly to the root.

Before find(C):

~~~text
    A  (root)
    |
    B
    |
    C
    |
    D
~~~

After find(D) with path compression:

~~~text
      A  (root)
    / | \
   B  C  D
~~~

The result of find does not change; only the parent structure is flattened. Subsequent finds on those nodes will be faster.

### 8.1. Recursive Implementation

~~~python
def find(self, x):
    if self.parent[x] != x:
        self.parent[x] = self.find(self.parent[x])
    return self.parent[x]
~~~

If x is not the root, call find on x's parent and update parent[x] to the returned root. As the recursion unwinds, every node on the path is linked directly to the root.

### 8.2. Iterative Implementation with Path Halving

Path halving updates each node to point to its **grandparent**, cutting the path roughly in half on each pass:

~~~python
def find(self, x):
    while self.parent[x] != x:
        self.parent[x] = self.parent[self.parent[x]]
        x = self.parent[x]
    return x
~~~

Example:

~~~text
Before:
  A
  |
  B
  |
  C
  |
  D
  |
  E

Path halving during find(E):
  A
 / \
B   C
   / \
  D   E
~~~

Following the path E → D → C → B → A, path halving makes E point to C, D point to C, and C point to A; B still points to A. The illustration accurately reflects the links after this find call.

### 8.3. Path Splitting

A closely related variant is path splitting: at each node, set that node's parent to its current grandparent, then continue along the old parent:

~~~python
def find(self, x):
    while self.parent[x] != x:
        old_parent = self.parent[x]
        self.parent[x] = self.parent[old_parent]
        x = old_parent
    return x
~~~

Full path compression, path halving, and path splitting are all path-flattening techniques. Combined with union by size/rank, they achieve the same asymptotic amortized bound \(O(\alpha(n))\).

### 8.4. Full Path Compression and Path Halving

| Variant | Update strategy | Characteristics |
| --- | --- | --- |
| Path compression | During recursive unwinding, every node on the path points straight to the root | Flattens the visited path |
| Path halving | Each visited node points to its grandparent | In-place update, typically iterative |
| Path splitting | Each visited node points to its grandparent, then continues via old parent | Also shortens the path during traversal |

There is no need to store a new height after path compression. The size/rank metadata used for union decisions continues to be managed at roots under its own rules.

## 9. Complete DSU: Union by Size and Path Compression

This is the version commonly used in practice:

~~~python
class DSU:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def _check(self, x):
        if x < 0 or x >= len(self.parent):
            raise IndexError("element out of range")

    def make_set(self):
        """Add a new element and return its ID."""
        x = len(self.parent)
        self.parent.append(x)
        self.size.append(1)
        self.components += 1
        return x

    def find(self, x):
        self._check(x)
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        return self.size[self.find(x)]

    def count_components(self):
        return self.components
~~~

In this version:

- The constructor creates n singleton sets.
- **make_set()** adds a new element with the next ID.
- **find(x)** uses path compression.
- **union(a, b)** uses union by size.
- **components** tracks the current number of sets.
- **component_size(x)** reads size at x's root.

### 9.1. Why Doesn't make_set Take x?

When DSU uses arrays indexed from 0 to n−1, the safe approach is to let the structure allocate the next ID as the current length. That way it is impossible to accidentally create the same ID twice.

If the application uses arbitrary keys like person names or UUIDs, a mapping layer from key to integer ID can be added; the core DSU keeps the parent/size arrays.

### 9.2. Iterative find Version

To avoid recursion, replace find in the class with path halving:

~~~python
def find(self, x):
    self._check(x)
    while self.parent[x] != x:
        self.parent[x] = self.parent[self.parent[x]]
        x = self.parent[x]
    return x
~~~

With union by size, the tree has height O(log n), so the recursive version above also has call depth bounded by O(log n). The iterative version remains useful when you want no call-stack dependency or run in an environment with low recursion limits.

## 10. Tracing a Sequence of make-set, find, and union

Initialize six elements:

~~~python
dsu = DSU(6)
~~~

Initially:

~~~text
parent = [0, 1, 2, 3, 4, 5]
size   = [1, 1, 1, 1, 1, 1]
components = 6
~~~

Each element is the root of its own set.

### 10.1. Merge Two Pairs

~~~python
dsu.union(0, 1)
dsu.union(2, 3)
~~~

One possible state:

~~~text
parent = [0, 0, 2, 2, 4, 5]
size   = [2, 1, 2, 1, 1, 1]
components = 4
~~~

The sets:

~~~text
{0, 1}  {2, 3}  {4}  {5}
~~~

### 10.2. Merging via Non-Root Elements

~~~python
dsu.union(1, 3)
~~~

The union function does not link 1 directly to 3. It calls find to obtain the root of each element, then attaches one root to the other.

Resulting partition:

~~~text
{0, 1, 2, 3}  {4}  {5}
~~~

The specific representative depends on argument order and tie-breaking policy in union by size. Either root choice represents the same partition.

### 10.3. Queries

~~~python
assert dsu.connected(0, 3)
assert dsu.connected(1, 2)
assert not dsu.connected(0, 4)
assert dsu.component_size(3) == 4
assert dsu.count_components() == 3
~~~

The find calls may change parent links due to path compression, but they do not alter the partition or the component count.

### 10.4. Adding a New Element

~~~python
new_id = dsu.make_set()
assert new_id == 6
assert dsu.count_components() == 4
assert dsu.component_size(new_id) == 1
~~~

The new element is a singleton set. It belongs to no other group until unioned.

## 11. Complexity: From quick-union to Optimized DSU

Let:

- n be the number of managed elements.
- m be the total number of operations after initialization.
- h be the height of a parent tree.

| Implementation | find | union | Notes |
| --- | --- | --- | --- |
| Quick-find | O(1) | O(n) | Union scans and relabels group IDs |
| Quick-union | O(h), worst-case O(n) | O(h) | Can create skewed trees |
| Union by size/rank | O(log n) worst-case | O(log n) worst-case | Height is bounded by O(log n) |
| Union by size/rank + path compression | O(α(n)) amortized | O(α(n)) amortized | Common practical DSU configuration |

**make_set** for a new element takes O(1) (amortized if the array must resize). **connected(a, b)** requires two finds so it is O(α(n)) amortized; **component_size(x)** requires one find and reading size at the root, also O(α(n)) amortized. Initializing n elements with parent/size arrays takes O(n) time and O(n) space.

### 11.1. The Inverse Ackermann Function α(n)

The Ackermann function grows extraordinarily fast. Its inverse, commonly denoted **α(n)**, grows extraordinarily slowly. For all data sizes encountered in practice, α(n) is just a very small integer.

Hence we often say find/union in optimized DSU have **nearly constant amortized cost**. Mathematically, however, α(n) should not be replaced by an absolute O(1) for all n.

### 11.2. Bound for an Entire Sequence of Operations

With n initial elements and m find/union operations, DSU using union by size/rank with path compression has total time:

~~~text
O(n + m α(n))
~~~

Where:

- O(n) is the initialization cost.
- O(m α(n)) is the total amortized cost of the operation sequence.

If k make_set operations are included to add elements, we can add O(k) for those creations and use N as the maximum total number of elements during the period under consideration.

### 11.3. Single-Operation Worst-Case vs. Amortized

O(α(n)) is an **amortized bound**, which does not mean every individual find takes nearly constant work in isolation.

Even when union by size guarantees O(log n) height, the first find along a deep path may still traverse O(log n) parents. Path compression makes subsequent calls along that path cheaper.

Therefore we must distinguish:

- **Worst-case from a given state:** find can take O(log n) under union by size/rank.
- **Amortized over the whole sequence:** find/union has an O(α(n)) bound per operation.

## 12. Why Do Path Compression and Union by Size Complement Each Other?

The two techniques solve two different problems:

- **Union by size/rank** limits how tall trees grow during merges.
- **Path compression** takes advantage of every find to shorten visited paths.

If only union by size is used, height stays O(log n), but paths do not automatically get shorter after queries.

If only path compression is used without a balanced merge rule, certain sequences of operations can still produce very deep trees before paths are compressed.

Combining both gives the O(α(n)) amortized bound.

### 12.1. Visualizing Before and After Queries

Before compression:

~~~text
       R
       |
       A
       |
       B
       |
       C
       |
       D
~~~

After find(D) with full path compression:

~~~text
       R
    / / \ \
   A B   C D
~~~

The next find on A, B, C, or D takes very few steps to reach R.

## 13. Contracts and Edge Cases

### 13.1. Unioning Elements Already in the Same Set

If:

~~~python
dsu.union(0, 1)
dsu.union(0, 1)
~~~

The second call must recognize that the two roots are identical and leave the structure unchanged:

- Do not decrement components again.
- Do not add size twice.
- Do not create invalid self-loops.

In the DSU class from section 9, union returns **False** when two elements are already in the same set, and True when two sets are actually merged.

### 13.2. Finding an Invalid Element

The DSU class in section 9 uses integer IDs from 0 to n−1 (plus IDs added by make_set). Negative elements or elements outside the current range raise IndexError.

If using arbitrary labels, verify the label exists in the map before translating to an internal ID.

### 13.3. Empty Set

DSU can be initialized with n = 0:

~~~python
empty = DSU(0)
assert empty.count_components() == 0
assert empty.parent == []
~~~

There are no valid elements to call find or union on. Such calls must raise an error according to the contract.

### 13.4. Representatives Can Change

After unioning two sets, the new root can be either of the two old roots depending on size/rank. If an application stores a root as a long-lived business ID, it can become stale after the next union.

Call find whenever you need the current representative. If you need a stable label such as the minimum group ID, store that label as metadata at the root and update it during union; do not force DSU to pick the smallest root because that can forfeit balancing benefits.

### 13.5. No Direct Support for Splitting Sets

Union only merges two sets. Standard DSU has no split operation to remove an element or subgroup from an existing set.

If the problem requires frequent group splitting, you need another data structure or an offline time-based design. You cannot arbitrarily alter one parent pointer to split a set because many descendants may depend on that node.
## 14. Application: Connectivity Checking in Undirected Graphs

Given an undirected graph with n vertices and edges added one by one, we want to answer whether two vertices u and v lie in the same connected component.

Initialize DSU with n vertices. For each edge (u, v), call union(u, v). After processing the edges, u and v are connected when:

~~~python
dsu.connected(u, v)
~~~

Example:

~~~text
Vertices: 0, 1, 2, 3, 4, 5
Edges: (0,1), (1,2), (3,4)

Components:
{0,1,2}  {3,4}  {5}
~~~

Result:

~~~python
graph_dsu = DSU(6)
for u, v in [(0, 1), (1, 2), (3, 4)]:
    graph_dsu.union(u, v)

assert graph_dsu.connected(0, 2)
assert graph_dsu.connected(3, 4)
assert not graph_dsu.connected(0, 4)
assert graph_dsu.count_components() == 3
~~~

DSU fits because new edges only merge components; we do not need to trace concrete paths between two vertices.

## 15. Application: Cycle Detection in Undirected Graphs

When processing an edge (u, v):

- If find(u) != find(v), the edge connects two previously separate components; union them.
- If find(u) == find(v), u and v already have a connecting path among the processed edges. Adding edge (u, v) creates a cycle in the undirected graph.

~~~python
def has_undirected_cycle(n, edges):
    dsu = DSU(n)

    for u, v in edges:
        if dsu.find(u) == dsu.find(v):
            return True
        dsu.union(u, v)

    return False
~~~

Example:

~~~python
assert not has_undirected_cycle(
    4, [(0, 1), (1, 2), (2, 3)]
)

assert has_undirected_cycle(
    3, [(0, 1), (1, 2), (2, 0)]
)
~~~

**Scope:** this check is for undirected graphs where edges are treated as distinct connections. For directed graphs, having two vertices in the same DSU set is not equivalent to detecting a directed cycle.

If the graph allows parallel edges, a second edge connecting the same two vertices forms a length-2 cycle under a multigraph model; if the application does not treat parallel edges as cycles, duplicate edges must be deduplicated under a separate contract.

## 16. Application: Kruskal's Minimum Spanning Tree Algorithm

Kruskal's algorithm builds a minimum spanning tree (MST) by processing edges in non-decreasing weight order:

1. Sort edges by weight.
2. Initialize each vertex as its own component.
3. For each edge (u, v) in order:
   - If u and v are already in the same component, skip the edge to avoid a cycle.
   - If in different components, add the edge to the MST and union the two components.
4. Stop when n−1 edges have been selected or all edges have been examined.

~~~python
def kruskal(n, edges):
    # edges consists of tuples (weight, u, v)
    ordered = sorted(edges)
    dsu = DSU(n)
    mst = []
    total_weight = 0

    for weight, u, v in ordered:
        if dsu.union(u, v):
            mst.append((u, v, weight))
            total_weight += weight
            if len(mst) == n - 1:
                break

    return mst, total_weight
~~~

Example:

~~~python
edges = [
    (4, 0, 1),
    (1, 0, 2),
    (3, 1, 2),
    (2, 1, 3),
    (5, 2, 3),
]

mst, weight = kruskal(4, edges)
assert len(mst) == 3
assert weight == 6
~~~

In the example, the edges of weight 1, 2, and 3 form a spanning tree of total weight 6. If the graph is disconnected, the algorithm returns a **minimum spanning forest**, as no single spanning tree can cover all vertices.

### 16.1. Kruskal Complexity

With V vertices and E edges:

- Sorting edges: O(E log E).
- find/union operations: O(E α(V)) amortized.

Total time:

~~~text
O(E log E + E α(V))
    = O(E log E)
~~~

In Kruskal's algorithm, sorting edges usually dominates; DSU makes checking and merging components very fast.

## 17. What DSU Does Not Do

DSU answers **whether elements are in the same component**. It does not store the full original connectivity structure of the graph.

From DSU's parent array alone, you cannot:

- Find the shortest path between two vertices.
- List the edges along an original path.
- Reconstruct the original spanning tree of the graph.
- Split a component after deleting an arbitrary edge.

DSU's parent links exist to serve group representatives, not necessarily as real edges in the graph.

If paths are needed, use BFS/DFS or an appropriate path-finding algorithm. If dynamic connectivity updates include edge deletions, standard DSU is not enough; you need more complex dynamic connectivity structures or offline time-based processing.

## 18. Invariant Checking and Testing DSU

### 18.1. Checking Valid Parents

A basic check:

~~~python
def assert_dsu_parent_forest(dsu):
    n = len(dsu.parent)

    for x in range(n):
        assert 0 <= dsu.parent[x] < n

    roots = 0
    for x in range(n):
        if dsu.parent[x] == x:
            roots += 1

    assert roots == dsu.components
~~~

This function verifies the parent range and root count. In a DSU constructed through a valid API, there are no multi-node cycles. When validating an untrusted parent array imported externally, add cycle detection to avoid infinite loops during find.

### 18.2. Checking Size at Roots

~~~python
def assert_root_sizes(dsu):
    counts = [0] * len(dsu.parent)

    for x in range(len(dsu.parent)):
        counts[dsu.find(x)] += 1

    for root, count in enumerate(counts):
        if dsu.parent[root] == root:
            assert dsu.size[root] == count
~~~

Calling find during validation may compress paths; that does not change the partition.

### 18.3. Testing Operation Sequences

~~~python
dsu = DSU(5)

assert dsu.count_components() == 5
assert dsu.union(0, 1) is True
assert dsu.union(1, 2) is True
assert dsu.union(0, 2) is False

assert dsu.connected(0, 2)
assert not dsu.connected(0, 3)
assert dsu.component_size(1) == 3
assert dsu.count_components() == 3

new_id = dsu.make_set()
assert new_id == 5
assert dsu.count_components() == 4

assert_dsu_parent_forest(dsu)
assert_root_sizes(dsu)
~~~

### 18.4. Cases That Should Be Included in Tests

- Initializing 0 elements, 1 element, and multiple elements.
- Unioning an element with itself.
- Unioning two elements already in the same set multiple times.
- Merging components of equal size.
- Merging a smaller tree into a larger tree and vice versa.
- Calling find repeatedly along the same path to observe path compression.
- Calling find/union with out-of-range IDs.
- Verifying components decreases by exactly one after each successful union.
- Verifying component_size returns the exact member count.

## 19. Common Mistakes

1. **Linking elements instead of linking roots:** union must find representatives before modifying parent.
2. **Not checking if roots are already equal:** can decrement components or add size multiple times.
3. **Attaching the larger tree to the smaller tree:** unnecessarily increases height, breaking union by size's O(log n) guarantee.
4. **Updating size at a non-root node:** only metadata at the root representing the component is meaningful.
5. **Confusing rank with size:** rank is not the element count; it only increments when two roots have equal rank.
6. **Assuming path compression balances everything on its own:** combine with union by size/rank to achieve the standard inverse Ackermann bound.
7. **Forgetting to assign the new root's parent:** otherwise the two trees remain separate.
8. **Treating the representative as a stable ID:** the root can change after subsequent unions.
9. **Reading size[x] when x is not a root:** must use size[find(x)].
10. **Using DSU to find paths:** DSU parent links are not original graph edges.
11. **Using standard DSU for split/edge-deletion operations:** the structure does not support efficient set splitting.
12. **Applying DSU cycle checks to directed graphs:** undirected connectivity does not accurately detect directed cycles.
13. **Saying every find is always O(1):** the O(α(n)) bound is amortized, not an absolute O(1) worst-case.
14. **Not defining a contract for nonexistent elements:** validate IDs/labels before accessing the parent array.

## 20. Self-Check

**Question 1.** What kind of relationship between elements does DSU represent?

**Question 2.** What do the three operations make_set, find, and union mean?

**Question 3.** Why is a set's representative not necessarily the smallest element?

**Question 4.** What are the complexity advantages and disadvantages of quick-find?

**Question 5.** In what situation can quick-union become O(n) for find?

**Question 6.** Which root does union by size choose as the parent?

**Question 7.** Why does union by size bound height to O(log n)?

**Question 8.** How does rank differ from size?

**Question 9.** Which parent links does path compression modify?

**Question 10.** How does path halving differ from full path compression?

**Question 11.** Why must union by size/rank be combined with path compression?

**Question 12.** State the total bound for n elements and m find/union operations.

**Question 13.** Does O(α(n)) mean every individual find is worst-case O(1)?

**Question 14.** When unioning two elements already in the same set, how do components and size change?

**Question 15.** Why is DSU used in Kruskal's algorithm to skip cycle-forming edges?

**Question 16.** Why can't DSU's parent array be used to reconstruct original graph paths?

<details>
<summary>Suggested Answers</summary>

1. A partition relation into pairwise disjoint sets; each element belongs to exactly one set.
2. make_set creates a singleton; find returns the representative; union merges the two sets containing two elements.
3. The representative is a root chosen by the merge policy; balancing size/rank is prioritized over key order.
4. Quick-find: find O(1), union O(n); suitable when find queries dominate and unions are rare.
5. When unions create a long skewed parent tree, a find at the end of the path must traverse O(n) nodes.
6. The root of the tree with smaller size is attached as a child of the larger tree's root.
7. Each time a node's depth increases, the size of its component at least doubles; this can happen at most log2(n) times.
8. Size is the number of elements; rank is a structural bound incremented when merging two roots of equal rank.
9. Nodes on the path from x to the root are linked directly to the root as recursion unwinds.
10. Path halving points visited nodes to their grandparent during traversal; full path compression links every node on the path straight to the root.
11. Union by size/rank prevents tall trees; path compression shortens visited paths. Together they yield the O(α(n)) amortized bound.
12. O(n + m α(n)), comprising initialization of n elements and m operations.
13. No. It is an amortized bound for a sequence; an individual find can take O(log n) under union by size/rank.
14. Nothing changes; union returns a non-merged status, does not decrement components, and does not add size again.
15. If both endpoints of an edge are already in the same component, a connecting path already exists; adding the undirected edge forms a cycle.
16. Parent links are created to represent groups and can change due to union/path compression; they are not original edges in the graph.

</details>

## Key Takeaways

**DSU (Union-Find)** maintains a partition into disjoint sets. **make_set** creates a singleton, **find** returns the set's representative, and **union** merges two sets by linking two roots. With a parent array, a root serves as its own parent; two elements are in the same set when they share the same root.

Quick-find has O(1) find but O(n) union; quick-union can create O(n)-tall trees. **Union by size/rank** keeps height O(log n), while **path compression/path halving** shortens paths during find. Combining both techniques yields total cost **O(n + m α(n))** for n elements and m operations. DSU is well suited for merge-only dynamic connectivity, undirected cycle detection, and Kruskal's algorithm; it does not support splitting sets or reconstructing original paths.
