# Path Compression, Path Splitting, and Parent Updates

**Disjoint Set Union (DSU)**, also called **Union–Find**, manages multiple disjoint sets. Every element belongs to exactly one set; we need to find the representative of the set containing a given element and merge two sets when needed. DSU represents sets as a **forest of trees**: each node points to its parent, while the root serves as its own parent and represents the entire set. When calling `find`, we can update parent pointers along the path so later lookups are faster. This technique is called **path compression**; the variants **path splitting** and **path halving** also shorten paths by updating parents during traversal.

This lesson belongs to the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will establish the invariants of the DSU forest, trace each change to the `parent` array, implement three representative-finding strategies, combine them with union by size/rank, prove why the updates preserve connected components, and analyze amortized complexity. The focus is understanding **when `parent[x]` may be changed, who it must point to, and why doing so does not change which set x belongs to**.

## 1. What Problem Does DSU Solve?

Suppose there are n elements and initially each element stands in its own set. The system needs to perform two primary operations:

- **Find(x):** find the representative of the set containing x.
- **Union(a, b):** merge the set containing a and the set containing b.

For example, a network has computers and connections added gradually. We want to know whether two machines currently belong to the same connected component. DSU can answer by comparing their representatives.

Common applications:

- Tracking connected components as edges are added to a graph.
- Detecting whether an edge connects two already-connected components.
- Grouping equivalent accounts, devices, or objects.
- Solving Kruskal's algorithm to build a minimum spanning tree.
- Tracking groups merged over time.

DSU supports merging efficiently, but is not designed to split a set into two sets. Once a union occurs, the standard structure does not store enough information to undo it arbitrarily.

## 2. Representing Each Set as a Tree

Each set is a rooted tree. Each node stores its parent index in the `parent` array:

~~~text
Set A:                 Set B:

       0                     4
      / \                   /
     1   2                 5
    /
   3

parent[0] = 0           parent[4] = 4
parent[1] = 0           parent[5] = 4
parent[2] = 0
parent[3] = 1
~~~

The root is the set's representative. Crucial convention:

\[
parent[root]=root.
\]

An element x finds its representative by following the parent chain:

\[
x,\ parent[x],\ parent[parent[x]],\ldots,root.
\]

We stop when `parent[x] == x`. A root points to itself, so `None` is not needed to mark roots.

## 3. DSU Forest Invariants

A valid DSU maintains these properties:

1. Every element has exactly one valid parent pointer.
2. Every node belongs to the same component as its parent.
3. Each component is a tree with exactly one root.
4. The root is the only node in the tree satisfying `parent[root] == root`.
5. Following parent pointers from any node eventually reaches a root; there are no multi-node cycles.
6. Two elements belong to the same set if and only if they have the same representative root.

Path compression, splitting, and halving only alter **how nodes are connected within the same tree**. They do not move nodes to a different tree and do not change the representative root. Thus they do not alter the partition relation among elements.

**Distinguishing two kinds of updates:** `union` changes the partition by connecting two roots; `find` with path compression only reshapes trees within an existing set.

## 4. Basic Find: Walking Parents to the Root

Before optimization, `find` only reads parent pointers:

~~~python
def find_basic(parent, x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Example:

~~~text
parent = [1, 2, 3, 3]

0 -> 1 -> 2 -> 3
               ^
               root
~~~

`find_basic(parent, 0)` visits 0, 1, 2 and returns 3. The function does not modify the `parent` array.

If a tree has height h, one find takes O(h). If union attaches roots arbitrarily without balancing, a tree can become a chain of n nodes and find takes O(n).

## 5. Full Path Compression

**Path compression** updates every node along the search path so it points directly to the root. After calling `find(x)`, the path from x has been flattened:

~~~text
Before:

0 -> 1 -> 2 -> 3
               ^
              root

After find(0):

0 --------\
1 ---------+--> 3
2 --------/
~~~

With the example `parent = [1, 2, 3, 3]`, after `find(0)`:

~~~text
parent = [3, 3, 3, 3]
~~~

Every node on the original path now points directly to 3. Other elements in the tree not on that path may not have been updated yet.

## 6. Recursive Path Compression

Recursive code expresses the definition directly:

~~~python
def find_compress_recursive(parent, x):
    if parent[x] != x:
        parent[x] = find_compress_recursive(parent, parent[x])
    return parent[x]


parent = [1, 2, 3, 3]
root = find_compress_recursive(parent, 0)

assert root == 3
assert parent == [3, 3, 3, 3]
~~~

Explaining the update line:

`parent[x] = find_compress_recursive(parent, parent[x])`

1. Recurse on x's current parent.
2. The recursive call finds the root and compresses the rest of the path.
3. Assign x's direct parent to the newly found root.
4. Return the root.

As the recursive calls unwind back up, every node on the stack is connected directly to the same root.

**Note:** the recursive approach uses O(h) call stack space for a path of length h. If the structure can contain very deep trees or lacks union by size/rank, the iterative version avoids language recursion depth limits.

## 7. Two-Pass Iterative Full Compression

We can achieve the same result as recursion without using the call stack:

**Pass 1:** walk parents to find the root.

**Pass 2:** walk the old path again, setting each node's parent to the root.

~~~python
def find_compress_iterative(parent, x):
    root = x

    # Pass 1: find the root.
    while parent[root] != root:
        root = parent[root]

    # Pass 2: compress every node on the path to the root.
    while parent[x] != x:
        next_node = parent[x]
        parent[x] = root
        x = next_node

    return root


parent = [1, 2, 3, 3]
assert find_compress_iterative(parent, 0) == 3
assert parent == [3, 3, 3, 3]
~~~

The variable `next_node` must be saved **before** changing `parent[x]`. If you write `parent[x] = root` before reading `parent[x]` to advance, you lose the link to the next node on the old path and may stop prematurely.

Two iterative passes use O(1) auxiliary space and update every node on the path. This is a good choice when you want full compression without recursion.

## 8. Path Splitting: Updating Parent to Grandparent

**Path splitting** updates the parent of each traversed node to its **current grandparent**, then continues traversing from the old parent. Thus, every node on the path is processed once:

~~~text
parent[x] = parent[parent[x]]
x = old parent of x
~~~

Code:

~~~python
def find_path_splitting(parent, x):
    while parent[x] != x:
        old_parent = parent[x]
        parent[x] = parent[old_parent]
        x = old_parent
    return x


parent = [1, 2, 3, 3]
assert find_path_splitting(parent, 0) == 3
assert parent == [2, 3, 3, 3]
~~~

Along path `0 → 1 → 2 → 3`:

1. At 0: old parent is 1, grandparent is 2. Update `parent[0] = 2`, then continue from 1.
2. At 1: old parent is 2, grandparent is 3. Update `parent[1] = 3`, then continue from 2.
3. At 2: parent is 3 and grandparent is also 3. Set `parent[2] = 3`, then move to 3.
4. At 3 (the root), finish.

Result:

~~~text
0 -> 2 -> 3
1 ------> 3
2 ------> 3
~~~

Node 0 does not necessarily point directly to the root after one splitting call. However, its path is shorter; subsequent finds continue shortening it.

## 9. Path Halving: Updating and Skipping a Level

**Path halving** also connects the current node to its grandparent, but after the update it moves the current variable to the **new parent** (i.e., the old grandparent). Therefore it typically updates roughly half of the nodes on the path:

~~~python
def find_path_halving(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


parent = [1, 2, 3, 3]
assert find_path_halving(parent, 0) == 3
assert parent == [2, 2, 3, 3]
~~~

Along path `0 → 1 → 2 → 3`:

1. At 0: update `parent[0] = 2`; advance x from 0 to 2.
2. At 2: update `parent[2] = 3`; advance x to 3.
3. At 3 (the root), finish.

Node 1 is not updated in this pass and still points to 2. Nonetheless, both 0 and 1 are now fewer levels away from the root than before.

**Key distinction:** splitting continues from the old parent; halving continues from the new parent after skipping a level. The two loops look nearly identical yet modify different sets of nodes.

## 10. Comparing the Three Parent-Update Strategies

Starting from the same initial path:

~~~text
0 -> 1 -> 2 -> 3(root)
~~~

Result after a single `find(0)`:

| Strategy | parent array after find | How it advances |
| --- | --- | --- |
| Full compression | `[3, 3, 3, 3]` | Compresses entire path to root |
| Path splitting | `[2, 3, 3, 3]` | Continues from old parent |
| Path halving | `[2, 2, 3, 3]` | Continues from new parent (old grandparent) |

All three strategies return root 3 and preserve the set. They differ in how many pointers are updated in one find call and the resulting tree shape afterward.

| Criterion | Full compression | Splitting | Halving |
| --- | --- | --- | --- |
| Nodes updated | Every node on path | Every visited node | Typically roughly every other node |
| Traversal passes | Two passes iteratively; one pass recursively | One pass | One pass, jumping two levels |
| Result after one find | Nodes on path point straight to root | Path shortened incrementally | Path shortened incrementally |
| Auxiliary space | O(1) iterative; O(h) call stack recursive | O(1) | O(1) |
| Guarantee with union by size/rank | Amortized nearly constant | Amortized nearly constant | Amortized nearly constant |

In practice, splitting and halving are often chosen because they need only a single iterative pass, whereas full compression completely flattens the path after find. Actual performance also depends on cache behavior, number of array writes, and runtime environment.

## 11. Why Is Replacing Parent with an Ancestor Still Correct?

Suppose x currently points to parent p, and p points to grandparent g:

~~~text
    x
    |
    v
    p
    |
    v
    g
    |
    v
   ...
    |
   root
~~~

Because x, p, and g lie on the same parent path, they belong to **the same component**. Replacing `parent[x] = p` with `parent[x] = g` merely skips an intermediate node. x still reaches the same root and cannot cross into another component.

A valid update must satisfy:

- The new target is an ancestor of x in the tree before the update.
- The path from the new target still leads to the old root.
- The root's parent pointer is never changed.
- No backward edge is created from an ancestor down to a descendant.

Full compression, splitting, and halving only link to the root or a grandparent ancestor. Hence they cannot create cycles and cannot change representatives.

**Never assign parents arbitrarily.** If `parent[x]` is set to a node in another tree, DSU will erroneously merge two sets without any union operation.

## 12. Union by Size: Keeping Trees Shallow from the Start

Path compression makes trees shallower as find is called. We can also prevent tall trees from forming by always attaching the smaller tree into the larger tree. This is **union by size**:

1. Find the roots of a and b.
2. If the two roots are identical, both elements are already in the same set; do nothing.
3. Compare the sizes of the two trees.
4. Make the smaller tree's root a child of the larger tree's root.
5. Add sizes at the new root.

~~~text
Tree A has 2 nodes:      Tree B has 4 nodes:

      rA                       rB
      |                      / | \
      a                     b  c  d

Union(A, B):

             rB
           / | \
          b  c  d
         /
       rA
       |
       a
~~~

We attach rA under rB because tree B is larger. Root rB remains the representative; the new size is 6.

If we always attach the smaller tree into the larger tree, pre-compression height does not exceed O(log n). Reason: every time a node gains one level of depth, the size of the tree containing it at least doubles.

## 13. Union by Rank: Using Rank Instead of Size

**Union by rank** stores a height-bounding estimate for each root:

- If the two roots have different ranks, attach the lower-rank root to the higher-rank root.
- If ranks are equal, choose one root as parent and increment that root's rank by 1.

~~~python
def union_by_rank(parent, rank, root_a, root_b):
    if root_a == root_b:
        return root_a

    if rank[root_a] < rank[root_b]:
        parent[root_a] = root_b
        return root_b

    if rank[root_a] > rank[root_b]:
        parent[root_b] = root_a
        return root_a

    parent[root_b] = root_a
    rank[root_a] += 1
    return root_a
~~~

Rank **is no longer the exact actual height** after path compression flattens the tree. It is metadata used to decide attachment direction; the rank value only increments when two roots have equal rank.

Union by size and union by rank are two common alternative strategies. There is no need to use both at the same time, though an implementation may store extra metadata for other purposes.

## 14. Complete DSU Implementation with Union by Size

The class below provides all three find variants for comparison. `union` uses full compression; the other find methods can still be called independently to observe parent updates.

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("Number of elements must be non-negative")
        self.parent = list(range(n))
        self.size = [1] * n

    def _check(self, x):
        if x < 0 or x >= len(self.parent):
            raise IndexError("Element out of DSU range")

    def find_basic(self, x):
        self._check(x)
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def find_compress(self, x):
        self._check(x)
        if self.parent[x] != x:
            self.parent[x] = self.find_compress(self.parent[x])
        return self.parent[x]

    def find_compress_iterative(self, x):
        self._check(x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        while self.parent[x] != x:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node
        return root

    def find_splitting(self, x):
        self._check(x)
        while self.parent[x] != x:
            old_parent = self.parent[x]
            self.parent[x] = self.parent[old_parent]
            x = old_parent
        return x

    def find_halving(self, x):
        self._check(x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find_compress(a)
        root_b = self.find_compress(b)

        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        return True

    def connected(self, a, b):
        return self.find_compress(a) == self.find_compress(b)

    def component_size(self, x):
        root = self.find_compress(x)
        return self.size[root]


dsu = DisjointSet(6)
assert dsu.union(0, 1)
assert dsu.union(1, 2)
assert dsu.union(3, 4)
assert dsu.connected(0, 2)
assert not dsu.connected(0, 4)
assert dsu.component_size(1) == 3
assert not dsu.union(0, 2)  # Already in the same component.
~~~

`size[root]` is meaningful only at roots. After a root is attached to another root, there is no need to update size on the node that is no longer a root; `component_size(x)` always finds the root before reading size.

## 15. Observing All Three Strategies on the Same Tree

To compare fairly, create three identical parent arrays:

~~~python
initial = [1, 2, 3, 3]

parent_full = initial.copy()
parent_split = initial.copy()
parent_half = initial.copy()

root_full = find_compress_iterative(parent_full, 0)
root_split = find_path_splitting(parent_split, 0)
root_half = find_path_halving(parent_half, 0)

assert root_full == root_split == root_half == 3
assert parent_full == [3, 3, 3, 3]
assert parent_split == [2, 3, 3, 3]
assert parent_half == [2, 2, 3, 3]
~~~

The result shows all three return the same root. The parent arrays differ because the update strategies differ, yet each array still describes the exact same set.

If you continue calling find on 0, paths get shorter and shorter. With full compression, 0 already points straight to the root after the first call; with splitting/halving, a later call can further shorten nodes that were not yet updated.

## 16. Combining find and union in the Connected Components Problem

Given an undirected graph with n vertices, each edge (u, v) indicates that two vertices are connected. We initialize a DSU with n singleton sets and union the two endpoints of each edge:

~~~python
def connected_components_dsu(n, edges):
    dsu = DisjointSet(n)
    for u, v in edges:
        dsu.union(u, v)

    groups = {}
    for vertex in range(n):
        root = dsu.find_compress(vertex)
        groups.setdefault(root, []).append(vertex)

    return list(groups.values())


edges = [(0, 1), (1, 2), (3, 4)]
groups = connected_components_dsu(6, edges)
assert sorted(sorted(group) for group in groups) == [
    [0, 1, 2], [3, 4], [5]
]
~~~

Each edge performs one union. After processing edges, vertices with the same root belong to the same connected component. Iterating over all vertices and grouping by root produces the list of components.

Path compression makes repeated root lookups faster. However, DSU only manages **connectivity equivalence**, not specific paths between two vertices. If you need to recover a path in the graph, you need a separate graph algorithm's edge/parent structure.

## 17. Complexity: Why Is It Nearly Constant?

Let:

- n be the number of elements.
- m be the number of find/union operations after initialization.
- h be the current height of a DSU tree.
- \(\alpha(n)\) be the inverse Ackermann function, which grows extraordinarily slowly.

| Configuration | find cost |
| --- | --- |
| Unbalanced, no compression | O(h), potentially O(n) |
| Union by size/rank, no compression | O(log n) worst-case |
| Path compression with union by size/rank | O(α(n)) amortized |
| Path splitting/halving with union by size/rank | O(α(n)) amortized |

With union by size/rank combined with any of these path-compression techniques, the total cost for a sequence of operations is:

\[
O((n+m)\alpha(n)).
\]

In practice, \(\alpha(n)\) is very small for all realistic data sizes, so operations are often regarded as nearly O(1) amortized.

**Amortized does not mean every single find takes O(1).** A first lookup along a long path can still traverse many parents; the low cost is averaged across the whole operation sequence thanks to earlier lookups flattening the tree.

## 18. When Should You Choose Compression, Splitting, or Halving?

All three techniques share the goal of shortening paths. The choice depends on implementation style and environment:

- **Recursive full compression:** short, readable, expresses the idea directly; call stack grows with path height.
- **Two-pass full compression:** non-recursive, compresses every node on the path to the root; traverses the path twice.
- **Path splitting:** single pass, updates parent for every traversed node; advances via old parent.
- **Path halving:** single pass, updates and skips one level; typically performs fewer writes than splitting.

For simple pedagogical explanations, full compression is easiest to illustrate. For high-performance DSU implementations, splitting or halving are popular choices. There is no universal rule that one variant is always fastest on every machine and workload; benchmark if raw performance is decisive.

## 19. Common Mistakes and Verification

### Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Stopping find when `parent[x]` differs from root without checking root | Can return an intermediate node | Loop until `parent[x] == x` |
| Overwriting parent before saving old parent | Loses path to continue update pass | Save `next_node` or `old_parent` first |
| Confusing splitting with halving | Updates wrong nodes or loops wrongly | Splitting advances via old parent; halving via new parent |
| Setting parent to an arbitrary node | Can wrongly merge two sets or form a cycle | Only link to an ancestor in the same tree |
| Changing the root's parent | Breaks self-parenting root invariant | Root always keeps `parent[root] == root` |
| Updating size at a non-root node and reading it | Returns wrong component size | Read size only after finding root |
| Using compression while unioning roots arbitrarily | Trees may remain very deep before find | Pair with union by size/rank |
| Assuming rank is actual height after compression | Uses stale metadata in union | Rank is a bound/estimate, never decremented after compression |
| Using DSU to split sets | Cannot restore pre-union relationships | Choose another structure if delete/rollback is needed |
| Assuming DSU stores graph paths | Cannot retrieve edges on a path | Store adjacency/parents of a graph algorithm separately |
| Not validating element indices | Out-of-bounds array access | Validate index range in the API |

### Verification Checklist

After a sequence of union/find calls:

1. Every `parent[x]` is a valid index.
2. Every root points to itself.
3. Following parent from every element ends at a root.
4. Find before and after compression returns the same root.
5. Compression/splitting/halving does not alter `connected(a, b)` results.
6. Unioning two elements in the same set does not change the component count.
7. Unioning two distinct sets decreases the component count by exactly one.
8. `size[root]` equals the actual number of elements in the component if size is maintained.

## 20. Application Workflow and Self-Check Questions

When implementing DSU:

1. **Initialize:** every element is the root of its own set, `parent[x] = x`.
2. **Find representative:** follow parent to root.
3. **Choose find strategy:** full compression, splitting, or halving.
4. **Update parent safely:** link a node only to the root or an ancestor in the same tree; save old parent before overwriting.
5. **Merge:** find both roots; if different, attach smaller tree to larger tree or use rank.
6. **Maintain metadata:** read size only at roots; increment rank when two roots have equal rank.
7. **Verify:** confirm finds before/after compression return the same representative and connected relations stay unchanged.
8. **Analyze sequence:** use O(α(n)) amortized when combining path compression with union by size/rank.

### Self-Check Questions

1. Why is DSU represented by a forest of trees rather than a single tree?
2. What condition identifies a root in the parent array?
3. Under what condition can basic find take O(n)?
4. Which nodes does full path compression update?
5. Why must the recursive version assign `parent[x]` after the recursive find call on the parent returns?
6. Which variable must the two-pass full compression version save so it does not lose the old path?
7. How does path splitting differ from path halving in its update statement and advancement of x?
8. Given path 0 → 1 → 2 → 3, how does the parent array change under each variant?
9. Why does linking x to its grandparent still preserve x's component?
10. How does union by size guarantee O(log n) height using the doubling-size argument?
11. Is rank still the tree's actual height after path compression?
12. Why must union by size/rank be combined with path compression to obtain O(α(n)) amortized?
13. Why can an individual find call still traverse many nodes?
14. Can DSU support splitting a set after union? Why?
15. Why can DSU answer whether two vertices are in the same component yet cannot reconstruct a specific path between them?

**Key Takeaways:** DSU represents each set as a tree in which **the root serves as its own parent and is the representative**. Full path compression links every node along the search path directly to the root; path splitting links the current node to its grandparent and advances via the old parent; path halving also links to the grandparent but jumps forward via the new parent. Every update must point to an ancestor in the same tree to preserve set membership. Combining any of these techniques with **union by size or rank** achieves **O(α(n)) amortized** cost over a sequence of operations.
