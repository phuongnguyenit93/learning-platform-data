# Set Representatives and the Parent Forest

## 1. Representing Multiple Disjoint Sets

Suppose we have elements A, B, C, D, E, and F. Initially, each element belongs to its own set. Later, the system receives requests to merge the set containing A with the set containing B, or to ask whether A and D currently belong to the same set.

We need a structure supporting two core operations:

- **Find(x):** determine the set currently containing element x.
- **Union(a, b):** merge the two sets containing a and b.

The **Disjoint Set Union (DSU)** data structure, also known as **Union-Find**, represents each set as a tree. Each element is a node; each node points to its parent. Together, the trees form a **parent forest**.

The root node of each tree represents the entire set. To find the representative of x, we follow parent links until reaching a node that serves as its own parent. To merge two sets, we find their two roots and attach one root to the other.

In the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on representatives and the parent forest representation: one set corresponds to one tree, the root is the representative, and each element has a unique parent path leading to a root. We will establish invariants, trace examples, analyze why arbitrary attachment can produce tall trees, and then introduce union by size/rank and path compression to keep the forest efficient.

**After this lesson, you can:**

1. Explain why DSU uses a forest of trees to represent multiple disjoint sets.
2. Identify the root and representative of an element from the parent array.
3. State the invariants regarding roots, parent paths, acyclicity, and partitioning.
4. Describe how find and union operate on the forest.
5. Explain why attaching roots arbitrarily can produce trees of height O(n).
6. Understand the role of union by size/rank and path compression on height and complexity.

## 2. The Disjoint Set Problem

A **partition** of a set of elements U is a division of U into non-empty subsets such that:

- Every element belongs to exactly one subset.
- Two distinct subsets have no elements in common.
- The union of all subsets equals U.

For example, with:

\[
U=\{A,B,C,D,E,F\}
\]

one possible partition is:

\[
\{\{A,B,C\},\{D,E\},\{F\}\}.
\]

These subsets are disjoint and cover all of U.

DSU maintains a partition that changes over time. The `union(a, b)` operation merges two blocks of the partition into one block; the `find(x)` operation reports the current block of x via its representative.

### 2.1. Scenario Example

An application manages connected devices:

- Initially, each device is its own component.
- When a connection between two devices is added, two components may merge into one.
- When needing to check whether two devices are in the same connected component, we compare their representatives.

DSU fits because the primary operations are **merging components** and **testing same-component membership**. This structure does not store full paths between two devices; it only stores the representative relationships of components.

## 3. Representative of a Set

Each set in DSU is associated with exactly one **representative**. In the parent-tree representation, the representative is the root node.

Example:

```text
       A
      / \
     B   C
        /
       D

The representative of A, B, C, and D is A.
```

Here:

- parent[A] = A: A is the root.
- parent[B] = A: B points directly to A.
- parent[C] = A: C points directly to A.
- parent[D] = C: D points to C, and C points to A.

Since every parent path ends at A, elements A, B, C, and D belong to the same set.

### 3.1. The Representative Is Not Necessarily the Smallest Element

The representative is a technical choice to identify the current set. It does not automatically mean:

- The element added first.
- The element with the smallest value.
- An element with a special ID.
- The element the application considers a "leader".

When merging, the algorithm may choose the root of the larger tree as the new root to keep trees shallow. Thus, the representative can change after a union operation.

If an application needs a stable business label, such as the smallest ID in a component, store that label as separate metadata at the root and update it on merges. Do not rely on the technical root happening to be the smallest element.

### 3.2. Comparing Representatives to Test Same-Set Membership

Two elements belong to the same set if and only if their representatives are identical:

\[
\boxed{a\sim b\iff find(a)=find(b)}
\]

This comparison of representatives answers questions about the **current component**. It does not tell you the specific path between a and b, nor does it tell you how many elements are in the set unless additional metadata is stored.

## 4. Parent Forest

A DSU consists of multiple disjoint trees. Every node has exactly one parent link:

- A root node points to itself.
- A non-root node points to another node in the same tree.
- No parent edges form a cycle.
- Every path following parent links eventually reaches a root.

Because each tree has exactly one root, the trees in the forest correspond to the disjoint sets.

Example:

```text
A forest consisting of three sets:

      A             D             F
     / \            |
    B   C           E
        /
       G

Set 1: {A, B, C, G}
Set 2: {D, E}
Set 3: {F}

Roots A, D, and F are the three representatives.
```

The diagram only illustrates pointer direction from child up to parent. When drawing trees, we normally place the parent above the child, but in memory each link is still parent[child] = parent_node.

### 4.1. Why Call It a Forest?

A tree has one root. DSU needs to represent multiple sets, so multiple independent trees can coexist. The collection of all those trees is called a forest.

When unioning two distinct sets, we attach two trees into one tree. The number of trees in the forest decreases by one. When unioning two elements already in the same tree, the forest does not change.

## 5. Parent Array Representation

If elements are numbered from 0 to n-1, we can use an array:

\[
parent[i]=\text{direct parent of element }i.
\]

Initially, each element is its own set and acts as its own root:

\[
parent[i]=i.
\]

Example with six elements:

```text
index:   0  1  2  3  4  5
parent: [0, 1, 2, 3, 4, 5]

Each element is the root of a single-node tree.
```

After merging several sets, the array might be:

```text
index:   0  1  2  3  4  5
parent: [0, 0, 0, 3, 3, 5]

Tree rooted at 0: {0, 1, 2}
Tree rooted at 3: {3, 4}
Tree rooted at 5: {5}
```

parent[2] = 0 means element 2 points directly to 0. Not every element in the same set has to point directly to the root; an element may point through several intermediate nodes.

### 5.1. Why Does a Root Point to Itself?

The convention parent[root] = root gives find a simple termination condition:

```text
FIND(x):
    while parent[x] != x:
        x = parent[x]
    return x
```

When encountering an element whose parent is itself, we know we have reached the root. There is no need for a special value like -1, null, or a separate sentinel to represent a root.

An alternative implementation might use parent[root] = -1, but every check must be adjusted consistently. This lesson uses the self-pointing root convention.

## 6. Dictionary Representation for Non-Integer Elements

If elements are names, device codes, or objects with identifiers, we can use a dictionary:

```python
parent = {
    "router-A": "router-A",
    "router-B": "router-B",
    "router-C": "router-C",
}
```

After merging B into A:

```python
parent["router-B"] = "router-A"
```

find("router-B") follows parent["router-B"] to "router-A", then stops because A is its own parent.

Arrays are generally more memory-efficient and offer fast direct indexing when IDs are contiguous integers. Dictionaries are more flexible when elements have arbitrary labels, though keys must be hashable and there is hash table overhead.

## 7. The Find Operation: Following Parents to the Root

find(x) returns the representative of the set containing x. In a parent forest, the algorithm follows parent pointers:

```text
FIND(x):
    if parent[x] == x:
        return x
    return FIND(parent[x])
```

Example:

```text
parent[D] = C
parent[C] = B
parent[B] = A
parent[A] = A

FIND(D):
D → C → B → A

Result: A
```

The number of find steps depends on the number of edges on the path from the node to the root, i.e., the node's depth.

### 7.1. Find Does Not Traverse Every Element in the Set

find(D) only follows a single parent path from D up to the root. It does not visit other branches and does not need to enumerate elements in the same set.

Thus, if a tree has one million nodes but D sits directly below the root, find(D) takes only one step. If D lies at the end of a chain of one million nodes, find(D) can take nearly one million steps without heuristics.

## 8. The Union Operation: Connecting Two Roots

To merge the set containing a and the set containing b:

1. Find root ra = find(a).
2. Find root rb = find(b).
3. If ra == rb, the two elements are already in the same set; do not change the forest.
4. If the two roots differ, attach one root as a child of the other root.

Simple pseudocode:

```text
UNION(a, b):
    ra = FIND(a)
    rb = FIND(b)

    if ra == rb:
        return false

    parent[rb] = ra
    return true
```

In this arbitrary attachment, we choose ra as the new root and set parent[rb] = ra. The opposite direction could be chosen; what matters is attaching **the root of one tree** to **the root of the other tree**.

### 8.1. Why Must We Attach Roots?

If you attach an arbitrary node of the first tree to an arbitrary node of the second tree, you can:

- Create links that no longer represent the entire set properly.
- Create cycles if the wrong node is chosen.
- Cause nodes in a tree not to share the intended single root.

When attaching two roots, each original tree has a unique root. Making one root a child of the remaining root yields a single new tree with one unique root, provided the two original trees were distinct.

### 8.2. Unioning Two Elements Already in the Same Set

If find(a) == find(b), union changes neither the structure nor the set count. It can return false to signal that no new merge occurred; if the two roots differed and were connected, return true.

This is useful when counting components:

- Initially there are n sets.
- Each successful union reduces the set count by one.
- An unsuccessful union leaves the set count unchanged.

## 9. Step-by-Step Union Trace Example

Initially there are six elements:

```text
parent = [0, 1, 2, 3, 4, 5]

{0} {1} {2} {3} {4} {5}
```

Execute union(0, 1):

```text
parent = [0, 0, 2, 3, 4, 5]

    0       2   3   4   5
    |
    1
```

Next union(1, 2):

- find(1) = 0.
- find(2) = 2.
- Attach root 2 to root 0.

```text
parent = [0, 0, 0, 3, 4, 5]

      0       3   4   5
     / \
    1   2
```

Next union(3, 4):

```text
parent = [0, 0, 0, 3, 3, 5]

      0          3       5
     / \         |
    1   2        4
```

Finally union(2, 4):

- find(2) = 0.
- find(4) = 3.
- Attach root 3 to root 0.

```text
parent = [0, 0, 0, 0, 3, 5]

          0                 5
        / | \
       1  2  3
             |
             4
```

The result has two sets: {0,1,2,3,4} and {5}. Root 0 represents the first set, and root 5 represents the second set.

## 10. Parent Forest Invariants

A valid DSU must maintain the following invariants.

### 10.1. Every Element Has Exactly One Parent

For every element x, parent[x] must exist and belong to the element universe. Every node has a single parent link.

### 10.2. Roots Point to Themselves

If x is a root:

\[
parent[x]=x.
\]

The root is the stopping point for every representative search in that tree.

### 10.3. No Cycles

There cannot be a chain such as:

\[
A\to B\to C\to A.
\]

If a cycle exists, find can loop forever because it never reaches a self-pointing root.

### 10.4. Every Parent Path Ends at Exactly One Root

Because each node has one parent and there are no cycles, following parents from any node must eventually stop at a root. Two nodes belong to the same set when their parent paths end at the same root.

### 10.5. Trees Are Disjoint

Each element belongs to only one tree. If two trees shared a node, they would actually be the same tree and have the same root.

### 10.6. Number of Trees Equals Number of Sets

Each tree has one root and represents one set. Therefore:

\[
\boxed{\text{current number of sets}=\text{number of roots in the forest}.}
\]

If a `components` variable is stored, it must equal the number of self-pointing nodes in `parent`.

## 11. Arbitrary Attachment Can Create Tall Trees

Simple union attaches root rb to root ra. If the argument order or root selection rule is uncontrolled, a long chain can form.

For example, sequentially connecting:

```text
union(1, 0)
union(2, 1)
union(3, 2)
union(4, 3)
union(5, 4)
```

With the pseudocode rule of attaching the second root to the first root, this call sequence makes each old root a child of the new element:

```text
5  (root)
|
4
|
3
|
2
|
1
|
0
```

The path from node 0 to the root has 5 edges. With n elements, height can reach n-1.

Then:

- find at the root takes O(1).
- find at the deepest node takes O(n).
- A sequence of n unions can create a skewed tree and make subsequent queries slow.

DSU needs a root-selection rule and path shortening to avoid this behavior.

## 12. Union by Size: Attaching the Smaller Tree to the Larger Tree

A simple way to control height is to store the **set size** at each root:

\[
size[root]=\text{number of elements in the tree rooted at root}.
\]

When merging two trees:

1. Find the two roots ra and rb.
2. Compare size[ra] and size[rb].
3. Attach the root of the smaller tree to the root of the larger tree.
4. Add the sizes at the new root.

Pseudocode:

```text
UNION_BY_SIZE(a, b):
    ra = FIND(a)
    rb = FIND(b)

    if ra == rb:
        return false

    if size[ra] < size[rb]:
        swap ra and rb

    parent[rb] = ra
    size[ra] = size[ra] + size[rb]
    return true
```

### 12.1. Why Attach the Smaller Tree to the Larger Tree?

When the smaller tree's root becomes a child of the larger tree's root, the depth of every node in the smaller tree increases by exactly one. However, the number of elements in the new tree is at least twice the size of the smaller tree:

\[
size_{new}\ge2\cdot size_{old}.
\]

Every time an element's depth increases by one because it is attached to another tree, the size of its component at least doubles. A component cannot have more than n elements, so a node's depth is bounded by:

\[
\boxed{height\le\lfloor\log_2 n\rfloor}
\]

by the union by size argument. This height guarantee holds with union by size even without path compression.

### 12.2. Size Is Only Meaningful at the Root

After rb is attached to ra, rb is no longer a root. The old value size[rb] is no longer used to represent the size of the current tree.

An implementation may:

- Keep the old value but only read size at roots.
- Or delete the size[rb] entry from a dictionary to make clear that metadata belongs only to roots.

The key rule is to update and read sizes only at current roots.

## 13. Union by Rank: Using Rank Instead of Size

Another option is storing **rank** at the root. Rank is a structural estimate/bound of the tree, not the element count.

Rules:

- If two roots have different ranks, attach the lower-rank root to the higher-rank root.
- If ranks are equal, choose one root as the parent and increment that root's rank by one.

Pseudocode:

```text
UNION_BY_RANK(a, b):
    ra = FIND(a)
    rb = FIND(b)

    if ra == rb:
        return false

    if rank[ra] < rank[rb]:
        swap ra and rb

    parent[rb] = ra

    if rank[ra] == rank[rb]:
        rank[ra] = rank[ra] + 1

    return true
```

Rank is not equal to the true height of the tree once path compression is used. It is metadata serving attachment-direction selection and preserves the relationships needed for complexity analysis.

### 13.1. How Do Size and Rank Differ?

| Criterion | Union by size | Union by rank |
| --- | --- | --- |
| Metadata | Number of nodes in component | Structural rank |
| Attachment rule | Smaller tree to larger tree | Lower rank to higher rank |
| When equal | Add sizes | Increment new root's rank by 1 |
| Meaning after path compression | Size remains the set's element count | Rank is not necessarily the actual height |
| Goal | Keep trees shallow | Keep trees shallow |

Both are standard heuristics and are usually combined with path compression. Only one attachment rule needs to be chosen; there is no need to use both size and rank simultaneously without a specific reason.

## 14. Path Compression: Compressing Paths During Find

Union by size/rank bounds height. We can also make subsequent finds faster with **path compression**.

When finding the root of x, after learning the root r, we update the nodes along the path so they point straight to r.

Before:

```text
       A  (root)
       |
       B
       |
       C
       |
       D
```

Call find(D) and compress the path:

```text
       A  (root)
     / | \
    B  C  D
```

Afterward, find(D) takes only one step to reach A.

### 14.1. Recursive Find with Path Compression

```python
def find(parent, x):
    if parent[x] != x:
        parent[x] = find(parent, parent[x])
    return parent[x]
```

If x is not the root, the function finds the parent's root and assigns x's new parent directly to that root. The return value is always the representative.

### 14.2. Path Compression Does Not Change Sets

Path compression only changes how we reach the root:

- It does not add elements.
- It does not remove elements.
- It does not change the representative root.
- It does not merge two different trees.

It makes the tree flatter while preserving the partition. This is an example of an operation optimizing representation without altering the structure's semantics.

### 14.3. Path Halving

An iterative variant called **path halving** updates each node to point to its grandparent while following the parent path:

```python
def find_with_path_halving(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
```

Path halving avoids recursion and shortens paths progressively. It also preserves the tree's root.

## 15. Combining Union by Size and Path Compression

A practical DSU typically combines:

1. find with path compression or path halving.
2. union attaching the smaller tree's root to the larger tree's root.

The two heuristics complement each other:

- Union by size/rank prevents tall trees right at merge time.
- Path compression flattens paths that have been accessed.

With n elements and m operations, the total time of an operation sequence using union by size/rank with path compression is bounded approximately by:

\[
O((n+m)\alpha(n)),
\]

where α(n) is the inverse Ackermann function, which grows extraordinarily slowly. In practice, for all feasible data sizes, this value is so small that each operation is often viewed as nearly constant amortized time.

Do not misinterpret this as "every find has worst-case O(1)". This is an **amortized** guarantee over a sequence of operations.

## 16. DSU Implementation in Python

The implementation below uses dictionaries to support elements with any hashable labels. It combines union by size with path halving.

```python
class DisjointSet:
    def __init__(self, elements):
        self.parent = {}
        self.size = {}
        self.components = 0

        for item in elements:
            if item in self.parent:
                raise ValueError(f"Duplicate element: {item!r}")

            self.parent[item] = item
            self.size[item] = 1
            self.components += 1

    def __len__(self):
        return len(self.parent)

    def find(self, item):
        if item not in self.parent:
            raise KeyError(item)

        # Path halving: link current node to its grandparent.
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]

        return item

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        # Always keep the smaller tree as the child tree.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        del self.size[root_b]
        self.components -= 1
        return True

    def same_set(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, item):
        root = self.find(item)
        return self.size[root]

    def count_components(self):
        return self.components

    def validate(self):
        # Verify every parent link points to a known element.
        for item, parent in self.parent.items():
            if parent not in self.parent:
                return False

        roots = {
            item
            for item, parent in self.parent.items()
            if item == parent
        }

        if len(roots) != self.components:
            return False
        if set(self.size) != roots:
            return False

        # Count actual elements ending at each root,
        # while detecting cycles.
        actual_sizes = {root: 0 for root in roots}

        for item in self.parent:
            current = item
            seen = set()

            while self.parent[current] != current:
                if current in seen:
                    return False
                seen.add(current)
                current = self.parent[current]

            actual_sizes[current] += 1

        return actual_sizes == self.size
```

`size` contains entries only for current roots. When a root becomes a child, its `size` entry is deleted; the new root's `size` is incremented. The `validate` method checks roots, component count, cycles, and the actual size of each tree.

## 17. Tracing Operations and Representative Changes

Create a DSU with elements:

```python
dsu = DisjointSet(["A", "B", "C", "D", "E"])

assert dsu.count_components() == 5
assert dsu.union("A", "B") is True
assert dsu.union("C", "D") is True
assert dsu.count_components() == 3

assert dsu.same_set("A", "B") is True
assert dsu.same_set("A", "C") is False

assert dsu.union("B", "C") is True
assert dsu.same_set("A", "D") is True
assert dsu.component_size("D") == 4
assert dsu.count_components() == 2
assert dsu.validate()
```

After the unions, one possible result is:

```text
        A                  E
      /   \
     B     C
           |
           D

First set: {A, B, C, D}
Second set: {E}
```

The specific root depends on order and the union by size rule. If another operation sequence picked root C instead of A, the partition would still be identical. We care whether two elements share the same root, rather than relying on the root's name.

## 18. When Should Metadata Be Stored at the Root?

DSU normally only needs parent, but extra metadata can be stored for each component:

- size[root]: number of elements.
- minimum[root]: smallest element under a business ordering.
- sum[root]: sum of element values.
- component_label[root]: stable representative label for the application.

When merging two sets, update metadata at the new root:

\[
metadata[newRoot]=combine(metadata[rootA],metadata[rootB]).
\]

For example, with sum:

\[
sum[newRoot]=sum[rootA]+sum[rootB].
\]

Metadata at the old root is no longer the primary source of truth after that root is attached to another tree.

### 18.1. Do Not Store Member Lists If Only Find/Union Are Needed

A DSU does not need to store a list of all elements in each set to answer whether two elements are in the same set. The parent forest is enough.

If the application frequently needs to enumerate members of a component, an auxiliary structure or scanning all elements and grouping by find(x) may be needed. Do not assume find itself returns a list of members.

## 19. Complexity and Heuristic Choices

Let n be the number of elements and h be the maximum height of the forest.

| Representation/heuristic | Find cost | Union cost | Worst-case height |
| --- | --- | --- | --- |
| Arbitrary root attachment, no compression | O(h) | O(h) for two finds and link | O(n) |
| Union by size or rank | O(log n) | O(log n) | O(log n) |
| Union by size/rank + path compression | O(α(n)) amortized | O(α(n)) amortized | Finds flatten trees over time |

With arbitrary attachment, union is not just a single parent assignment: it must find both roots first, so cost depends on the heights of both trees.

### 19.1. Space

- parent array: O(n).
- size or rank array: O(n).
- Dictionary for arbitrary elements: O(n) plus hash table overhead.
- Path compression only modifies parent links; it does not allocate a new node per operation.

### 19.2. When Is DSU a Good Fit?

DSU is particularly effective when operations are primarily:

- Merging two sets.
- Checking whether two elements are in the same component.
- Counting components.
- Retrieving component metadata via the root.

DSU is not directly suitable for all dynamic queries. In particular, it does not support splitting a set into two arbitrary sets via a single simple operation; union is a monotonic merging operation.

## 20. Applications: Connected Components and Kruskal

### 20.1. Connected Components in an Undirected Graph

Given an undirected graph G=(V,E), initially each vertex is a component. For each edge (u,v), we call union(u,v).

After processing all edges:

- Two vertices have the same find if they lie in the same connected component.
- The number of components is dsu.count_components().

```python
def connected_components_count(vertices, edges):
    dsu = DisjointSet(vertices)

    for u, v in edges:
        dsu.union(u, v)

    return dsu.count_components()


vertices = [0, 1, 2, 3, 4, 5]
edges = [(0, 1), (1, 2), (3, 4)]

print(connected_components_count(vertices, edges))  # 3
```

### 20.2. Kruskal's Algorithm

Kruskal's algorithm builds a minimum spanning tree by considering edges in increasing weight order. DSU helps check whether an edge connects two different components or forms a cycle:

1. Sort edges by increasing weight.
2. For edge (u,v), if find(u) != find(v), select the edge and union(u,v).
3. Stop when |V|-1 edges have been selected or all edges have been examined.

DSU makes the component checking/merging part very fast; edge sorting is typically the dominant part of the overall complexity.

## 21. What DSU Does Not Do

DSU answers component questions; it does not store the full initial connectivity structure.

- If two vertices are in the same set, DSU does not tell you the specific path between them.
- If an edge is deleted from the graph, DSU does not know whether a component needs to split.
- If you want to delete an element or split a set, there is no simple standard operation for it.
- If you want to list elements in a set, you need to scan or maintain extra metadata/structures.
- If representatives change after union, you should not use the root as a durable business ID.

This is why you must choose structures according to the primary operations of the problem. DSU excels at merging and connectivity checks, but does not replace adjacency lists, search trees, or dynamic structures that support deletion/splitting.

## 22. Common Mistakes

### Mistake 1 — Thinking Every Node Points Directly to the Root

This is only true after paths have been compressed or in a very flat tree. The basic invariant only requires that following parents eventually reaches the root.

### Mistake 2 — Using an Arbitrary Element as Parent in Union

You must attach the roots of the two trees. Arbitrary attachment can create cycles or corrupt the component representation.

### Mistake 3 — Forgetting the Case Where Elements Are Already in the Same Set

If find(a) == find(b), union must not point a root to itself or decrement the component count.

### Mistake 4 — Assuming the Root Is the Smallest Element

The root is chosen by the union heuristic, not necessarily by key order. If the minimum value is needed, store separate metadata.

### Mistake 5 — Updating Size at a Non-Root Node

Size is only meaningful at the current root. After attaching a root as a child, update size at the new root.

### Mistake 6 — Counting Sets as the Number of Elements

Initially the number of sets equals the number of elements. After each successful union, the number of sets decreases by one; you need a components counter or to count roots.

### Mistake 7 — Confusing Path Compression with Union

Path compression only shortens parent paths within the same tree. It does not merge two different sets.

### Mistake 8 — Confusing Rank with Actual Height

After path compression, tree height may decrease while rank does not necessarily decrease. Rank is heuristic metadata, not the current edge count to the deepest leaf.

### Mistake 9 — Assuming Every Find Is Always O(1)

The nearly constant guarantee is amortized when combining union by size/rank with path compression. Individual calls should not be described as worst-case O(1).

### Mistake 10 — Using DSU for Graphs with Dynamic Edge Deletions

Standard DSU handles merging components, but cannot easily split components when edges are deleted. Dynamic connectivity problems require different structures/algorithms.

## 23. Invariant Verification and Exercises

When verifying a parent forest, check:

1. Every element in the data domain has a parent entry.
2. Every parent value points to a valid element.
3. Every root points to itself.
4. There are no cycles.
5. Every element terminates at exactly one root.
6. The number of roots matches the number of components.
7. Size at each root matches the number of elements actually belonging to that tree.

### Self-Check Exercises

**Exercise 1 — Finding Representatives.** With parent = [0, 0, 1, 3, 3, 4], find the representatives of elements 2 and 5, and count the number of sets.

**Exercise 2 — Root Invariant.** If parent[4] = 4, what does that indicate? Can you conclude element 4 is a singleton set?

**Exercise 3 — Union.** With parent = [0, 0, 2, 3], perform union(1, 2) by attaching the second root to the first root. Write the new parent array.

**Exercise 4 — Same-Set Union.** If find(0) == find(2), does union(0,2) decrease the number of components? Why?

**Exercise 5 — Skewed Tree.** A parent tree with n nodes forms a chain. How many steps does find at the deepest node take in the worst case?

**Exercise 6 — Union by Size.** One tree has 3 elements, another has 5 elements. Which root should become the parent? What is the new size?

**Exercise 7 — Doubling Argument.** Why does union by size ensure an element's depth increases at most floor(log₂ n) times?

**Exercise 8 — Rank.** Two roots of equal rank are merged. How does the new root's rank change? What if the ranks are different?

**Exercise 9 — Path Compression.** With path X → Y → Z → R where R is the root, after find(X) with path compression, how can the parents of X and Y be updated?

**Exercise 10 — Distinguishing Operations.** Why does path compression not reduce the number of sets?

**Exercise 11 — Application.** A graph has 7 vertices and after processing edges has 3 connected components. How many roots does the DSU have?

**Exercise 12 — Limitations.** Why can't standard DSU handle deleting an arbitrary edge by simply editing a few parent links?

### Selected Answer Hints

- **Exercise 1:** 2 → 1 → 0, so representative is 0; 5 → 4 → 3, representative is 3. There are two sets with roots 0 and 3.
- **Exercise 2:** 4 is a root; you cannot conclude the set contains only 4 because other nodes may point to 4.
- **Exercise 3:** find(1)=0, find(2)=2; attach 2 to 0, new array [0, 0, 0, 3].
- **Exercise 4:** No; both elements are already in the same set so union leaves the forest and component count unchanged.
- **Exercise 5:** At most n-1 parent links.
- **Exercise 6:** The root of the 3-element tree becomes a child of the root of the 5-element tree; new size is 8.
- **Exercise 7:** Each time depth increases, the size of the element's component at least doubles; size cannot exceed n, so the number of increases is logarithmic.
- **Exercise 8:** If equal, the new root's rank increases by 1; if different, attach lower rank to higher rank and rank stays unchanged.
- **Exercise 9:** Both X and Y can be linked directly to R; the root does not change.
- **Exercise 10:** Path compression only changes parent paths within the same tree; the number of roots does not change.
- **Exercise 11:** 3 roots.
- **Exercise 12:** An edge may or may not be a bridge; remaining connecting paths must be known. The parent forest does not store enough edge structure to determine component splitting.

## 24. Key Takeaways

DSU represents a partition using a **parent forest**: every element has one parent, a root points to itself and represents the entire set containing it. find(x) follows parents to the root; two elements are in the same set when they share the same representative. union(a,b) finds both roots and attaches one as a child of the other; if both roots are already identical, the partition does not change. Arbitrary attachment can create O(n)-tall trees, so practical DSUs use union by size or rank to bound height, combined with path compression to shorten visited paths. With both heuristics, operation sequences have nearly constant amortized cost O(α(n)); representatives remain technical labels that can change after merges.
