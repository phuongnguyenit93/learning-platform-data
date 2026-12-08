# The Problem of Managing Disjoint Groups

A social network platform needs to know whether two accounts belong to the same connected group. A network system needs to merge computers into connected networks. A minimum spanning tree algorithm needs to know, when adding an edge, whether the two vertices are already in the same component. These problems share a common trait: **elements are divided into disjoint groups, and groups can be merged over time**.

The **Disjoint Set Union (DSU)** data structure, also known as **Union-Find** or disjoint sets, is designed for that exact workload. DSU maintains a partition of a set of elements: every element belongs to exactly one group; two different groups share no common elements. We can create a singleton group, find the representative of the group containing an element, and merge two groups. With two optimizations—**union by size/rank** and **path compression**—the operations have nearly constant amortized cost, commonly expressed using the inverse Ackermann function \(\alpha(n)\).

This lesson belongs to the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose the right data structure. This lesson introduces the problem of managing disjoint groups, the partition model, the three core operations, and why DSU is efficient when groups are only merged.

## 1. Learning Objectives

After this lesson, you can:

1. Explain a partition of a set of elements and the meaning of pairwise disjoint groups.
2. Identify problems suited to DSU: adding connectivity relationships and querying whether two elements belong to the same component.
3. Describe the three operations `make_set`, `find`, and `union`.
4. Explain how DSU is represented as a forest of trees and why the root of each tree is the group representative.
5. State the invariants of the `parent` array and how to identify a root.
6. Distinguish naive union from union by size or union by rank.
7. Describe path compression and how it flattens paths when calling `find`.
8. Implement DSU in Python with union by size and path compression.
9. Analyze the \(O(\alpha(n))\) amortized complexity of an optimized sequence of operations.
10. Apply DSU to connectivity checking, cycle detection in undirected graphs, and Kruskal's algorithm.
11. Recognize the limitations of basic DSU, especially when removing relationships or splitting a group is required.
12. Choose DSU over BFS/DFS or other structures based on the types of updates and queries.

## 2. The Partition Problem: What Are Disjoint Groups?

### 2.1. A Set of Elements Divided into Groups

Suppose there are six computers:

\[
U=\{A,B,C,D,E,F\}.
\]

Initially, each computer stands alone in its own group:

\[
\{\{A\},\{B\},\{C\},\{D\},\{E\},\{F\}\}.
\]

After learning that A connects to B, and B connects to C, we merge the related groups:

\[
\{\{A,B,C\},\{D\},\{E\},\{F\}\}.
\]

Later, if D connects to E:

\[
\{\{A,B,C\},\{D,E\},\{F\}\}.
\]

Each element belongs to exactly one group. Two different groups do not contain the same element. The union of all groups equals the entire set U. A collection of groups satisfying these three conditions is called a **partition** of U.

### 2.2. Conditions of Disjoint Sets

A partition \(\mathcal{P}\) of U has the following properties:

- Each group is non-empty.
- Every element of U lies in some group.
- Each element lies in exactly one group.
- For any two distinct groups S and T: \(S\cap T=\varnothing\).

Example:

~~~text
Group 1: {A, B, C}
Group 2: {D, E}
Group 3: {F}

No element appears in two groups.
~~~

DSU does not need to store sets directly as member lists to perform merges. It stores a compact representation using parent links in a forest of trees.

### 2.3. Equivalence Relation

"Belonging to the same group" is an equivalence relation. For a relation \(\sim\), we have:

1. **Reflexive:** \(a\sim a\).
2. **Symmetric:** if \(a\sim b\) then \(b\sim a\).
3. **Transitive:** if \(a\sim b\) and \(b\sim c\) then \(a\sim c\).

Each group is an equivalence class. When we add a connection relation between two elements, DSU merges the two equivalence classes containing them. The new relation is understood under transitive closure: if A connects to B and B connects to C, all three belong to the same group, even if there has been no direct operation connecting A to C.

### 2.4. "Disjoint" Does Not Mean No Relationships Between Members

A group can contain many elements, and its members can be related to one another. "Disjoint" only means **two different groups have no elements in common**.

For example, group \(\{A,B,C\}\) and group \(\{D,E\}\) are disjoint. The connectivity relationship inside the first group can be formed by edges A—B and B—C; there does not need to be a direct edge A—C.

## 3. Three Core Operations: make-set, find, union

DSU provides three conceptual operations.

### 3.1. `make_set(x)`: Create a Singleton Group

Create a group containing only x:

\[
\{x\}.
\]

In the forest representation, x becomes a root:

\[
parent[x]=x.
\]

If there are n initial elements, we typically call `make_set` for each element. The total initialization cost is O(n).

### 3.2. `find(x)`: Find the Group Representative

`find(x)` returns the **representative** of the group containing x. In the parent-tree representation, the representative is the root of the tree containing x:

\[
parent[root]=root.
\]

Example:

~~~text
        A
       / \
      B   C
         /
        D

parent[A] = A
parent[B] = A
parent[C] = A
parent[D] = C
~~~

`find(D)` follows parents:

\[
D\rightarrow C\rightarrow A
\]

and returns A.

The representative is an internal identifier of the group. It is not necessarily the smallest element, the earliest created element, or an ID with business meaning.

### 3.3. `union(a, b)`: Merge Two Groups

To merge the group containing a and the group containing b:

1. Find \(r_a=find(a)\).
2. Find \(r_b=find(b)\).
3. If \(r_a=r_b\), the two elements are already in the same group; there is nothing to merge.
4. If they differ, attach one root under the other root to form a single new group.

Example:

~~~text
Before union(B, D):

Group 1:      Group 2:
    A             E
   / \           /
  B   C         D

After union(B, D):

                A
              / | \
             B  C  E
                   |
                   D
~~~

The diagram only illustrates the idea of merging. The actual parent structure is determined by the root selection rule; DSU does not need to preserve the exact tree shape shown in the drawing.

### 3.4. `union` Does Not Always Change the Structure

If `find(a) == find(b)`, the two elements already belong to the same group. Calling `union(a, b)` again does not reduce the number of groups and does not create a new cycle in the forest.

A useful API returns:

- `True` if the two groups were different and have just been merged.
- `False` if they were already in the same group.

This return value is very useful in Kruskal's algorithm to know whether the edge under consideration connects two different components or forms a cycle.

## 4. Representing DSU as a Forest of Trees

### 4.1. The parent Array

For elements numbered 0 through n−1, DSU can use an array:

~~~python
parent = [0, 1, 2, 3, 4, 5]
~~~

Initially every element is its own root. After some merges, for example:

~~~python
parent = [0, 0, 0, 3, 3, 5]
~~~

elements 0, 1, 2 belong to the tree rooted at 0; 3, 4 belong to the tree rooted at 3; 5 is a singleton group.

Each position i stores the direct parent of i. To find the representative, follow `parent` until reaching a self-pointing node.

### 4.2. A Forest Instead of a Single Tree

If set U is currently divided into three groups, the structure has three trees. Together, all the trees form a **forest**:

~~~text
       0             3             5
      / \            |
     1   2           4

Three roots: 0, 3, 5
Component count: 3
~~~

Each root represents one group. When unioning two groups, we attach one root under the remaining root, so the number of trees in the forest decreases by one.

### 4.3. Acyclicity Invariant

Parent links must form a forest directed toward roots:

- Every node has exactly one parent.
- A root points to itself.
- From every node, following parent links eventually reaches a root.
- There are no multi-node cycles.

If an update bug makes A point to B and B point to A, `find` can loop infinitely. Therefore, when merging, attach only **the root of one tree** to **the root of the other tree**—never attach two arbitrary nodes.

### 4.4. Representative Invariant

Every element in the same group must find the same root:

\[
a\text{ and }b\text{ are in the same group}
\iff find(a)=find(b).
\]

This is the core membership test of DSU. We do not need to compare all members of two sets; we only need to find two representatives.

## 5. Naive Union and the Tall Tree Problem

### 5.1. Always Attaching the First Root Under the Second Root

A simple approach is:

~~~python
def union_naive(a, b):
    root_a = find(a)
    root_b = find(b)

    if root_a == root_b:
        return False

    parent[root_a] = root_b
    return True
~~~

This approach is correct with respect to partitioning, but it does not control height. If unions chain roots one after another, the tree can become linearly tall:

~~~text
0
 \
  1
   \
    2
     \
      3
       \
        4
~~~

`find(4)` may have to traverse many links. With n elements, a single find can be O(n) in the worst case.

### 5.2. Why Does Tree Shape Matter?

`find(x)` traverses the parent links from x to the root. The longer the path, the more time it takes. DSU does not need a height-balanced tree in the strict AVL sense; it only needs to keep trees shallow so finding representatives is fast.

Two standard optimizations solve this problem:

- **Union by size/rank:** when merging, attach the smaller tree under the larger tree.
- **Path compression:** when finding the root, shorten paths by making nodes point directly to the root.

## 6. Union by Size: Attaching the Smaller Tree Under the Larger Tree

### 6.1. Idea

We maintain `size[root]`, the number of elements in the group represented by root.

When merging two roots:

- If tree A is smaller than tree B, attach root A under root B.
- If tree B is smaller than tree A, attach root B under root A.
- If they are equal, choose one root as the parent and add the sizes.

Example:

~~~text
Tree A has 2 elements:    Tree B has 4 elements:

       A                         D
      /                         / \
     B                         E   F
                                  /
                                 G

Attach smaller tree A under larger tree D.
~~~

### 6.2. Why Does Union by Size Bound Height to O(log n)?

Consider a node x: its depth increases only when the root of the tree containing x is attached under another root. By union by size, the new tree receiving x must have size at least double the old tree:

\[
size_{new}\ge 2\cdot size_{old}.
\]

Every time the depth of x increases by one, the size of the group containing x at least doubles. With n elements total, this can happen at most \(\lfloor\log_2 n\rfloor\) times.

Therefore, tree height does not exceed O(log n) when using union by size alone, even without path compression.

### 6.3. Only the Root's size Is Meaningful

After root B is attached under root A:

- `size[A]` is updated to the combined size.
- `size[B]` is no longer the current group size because B is no longer a root.

We only read `size` at roots. There is no need to update size for every node in the tree.

## 7. Union by Rank: Using Rank Instead of Size

A similar optimization is union by rank.

- `rank[root]` is an upper bound related to the tree's height.
- When two roots have different ranks, attach the lower-rank root under the higher-rank root.
- When two ranks are equal, choose one root as the parent and increment the new root's rank by one.

Rank is not always equal to the actual height after path compression. Path compression can make the tree shorter, yet rank does not decrease; it still serves as the measure for deciding merges.

### 7.1. Comparing Size and Rank

| Criterion | Union by size | Union by rank |
| --- | --- | --- |
| Stored info | Number of elements at each root | Rank at each root |
| When two roots differ | Smaller tree under larger tree | Lower rank under higher rank |
| When equal | Add sizes | Increment new root's rank |
| Intuitiveness | Actual group size | Structural upper bound on height |
| Combined with path compression | Effective | Effective |

Both strategies achieve very strong complexity guarantees when combined with path compression. In practice, union by size is often easier to explain because size is also useful for answering how many elements are in a group.

There is no need to store both size and rank simultaneously if the application does not use both pieces of information.

## 8. Path Compression: Compressing the Path During find

### 8.1. Before Compression

Suppose an element lies deep in a tree:

~~~text
A
|
B
|
C
|
D
|
E

find(E) traverses E -> D -> C -> B -> A
~~~

`find(E)` must traverse four parent links.

### 8.2. After Path Compression

Once root A is found, we can update the nodes along the path to point directly to A:

~~~text
      A
   / / \ \
  B C   D E

The next find(E) takes only one step.
~~~

This is **path compression**. It does not change which group any element belongs to; it only changes the parent representation so subsequent lookups are faster.

### 8.3. Recursive Implementation

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

The assignment `parent[x] = find(parent[x])` makes x point directly to the root after the recursive call finishes.

### 8.4. Two-Pass Iterative Implementation

Recursion can be avoided using two passes:

1. Walk up to find the root.
2. Walk the same path again, setting each node's parent to the root.

~~~python
def find(x):
    root = x

    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next_node = parent[x]
        parent[x] = root
        x = next_node

    return root
~~~

The iterative approach is useful when you want to avoid call stack depth and make explicit when links are updated.

### 8.5. Path Halving and Path Splitting

Besides full path compression, there are other variants:

- **Path halving:** at each step, make the current node jump to its grandparent.
- **Path splitting:** while walking up, update each visited node's parent to the root or the next parent depending on the implementation variant.

These variants also reduce path length and are often used in high-performance implementations. The practice section will use two-pass path compression because it is easy to verify.

## 9. Complete DSU Implementation in Python

The example below uses integer elements from 0 to n−1, union by size, and iterative path compression.

### 9.1. The DisjointSet Class

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.component_count = n

    def _check(self, x):
        if not isinstance(x, int) or not 0 <= x < len(self.parent):
            raise IndexError(f"element out of range: {x}")

    def find(self, x):
        self._check(x)

        # Pass 1: find the root.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Pass 2: compress every node on the path to the root.
        while self.parent[x] != x:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node

        return root

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        # Attach the smaller tree under the larger tree.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.component_count -= 1

        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        root = self.find(x)
        return self.size[root]

    def count(self):
        return self.component_count
~~~

### 9.2. Trying It Out

~~~python
dsu = DisjointSet(6)

assert dsu.count() == 6

assert dsu.union(0, 1) is True
assert dsu.union(1, 2) is True
assert dsu.union(3, 4) is True

assert dsu.connected(0, 2) is True
assert dsu.connected(0, 4) is False
assert dsu.component_size(1) == 3
assert dsu.component_size(4) == 2
assert dsu.count() == 3

# Two elements already in the same group: does not reduce component count.
assert dsu.union(0, 2) is False
assert dsu.count() == 3

assert dsu.union(2, 4) is True
assert dsu.connected(0, 3) is True
assert dsu.component_size(3) == 5
assert dsu.count() == 2
~~~

Note: the representative can be 0, 1, or 2 depending on merge order and size tie-breaking. You should not write tests requiring `find(0) == 0` unless the algorithm explicitly specifies a fixed root. Instead, test that elements in the same group share the same representative, and that group counts and sizes are correct.

### 9.3. Listing All Groups

DSU is normally optimized for find/union, not for listing the members of a group. If you need a snapshot of the current groups, you can iterate over all elements and group them by root:

~~~python
def all_groups(dsu):
    groups = {}

    for x in range(len(dsu.parent)):
        root = dsu.find(x)
        groups.setdefault(root, []).append(x)

    return list(groups.values())
~~~

Example:

~~~python
dsu = DisjointSet(5)
dsu.union(0, 1)
dsu.union(3, 4)

groups = all_groups(dsu)

# The groups are {0,1}, {2}, {3,4}; group order may vary.
assert {frozenset(group) for group in groups} == {
    frozenset({0, 1}),
    frozenset({2}),
    frozenset({3, 4}),
}
~~~

Listing requires scanning n elements and calling find; the overall cost is O(n α(n)) under an optimized operation sequence. The result is a snapshot as a list, not a group structure maintained separately by DSU.

## 10. Managing Elements with Arbitrary Labels

In the previous example, elements were consecutive integers. An application might use machine names, account IDs, or string identifiers.

We can map labels to indices:

~~~python
labels = ["server-A", "server-B", "server-C"]
index = {label: i for i, label in enumerate(labels)}

dsu = DisjointSet(len(labels))

dsu.union(index["server-A"], index["server-B"])

same_group = dsu.connected(
    index["server-A"],
    index["server-B"],
)
~~~

If the set of elements is known upfront, this mapping keeps DSU in a compact array form. If elements appear dynamically, a dictionary can assign a new index whenever an unseen label arrives:

1. Check the label in `index`.
2. If not present, allocate a new index and create a singleton.
3. Use that index for find/union.

A dynamic DSU implementation must grow `parent` and `size` safely; you should never access an unregistered label and treat it as a valid element.

## 11. Application 1: Checking Network Connectivity

Suppose there are n computers and undirected connections are added gradually. We want to answer:

> Are computers u and v currently in the same connected network?

Each computer is an element. Each new connection between u and v corresponds to:

~~~python
dsu.union(u, v)
~~~

Query:

~~~python
dsu.connected(u, v)
~~~

If two computers share the same root, they are in the same connected component, possibly through a multi-hop chain of connections.

### 11.1. Example

Edges are added in order:

~~~text
(0, 1)
(1, 2)
(3, 4)
(2, 4)
~~~

After the first three edges:

~~~text
Group A: {0, 1, 2}
Group B: {3, 4}
Group C: {5}
~~~

After edge (2, 4):

~~~text
New group: {0, 1, 2, 3, 4}
Remaining group: {5}
~~~

At this point `connected(0, 3)` is True because path 0—1—2—4—3 exists in the undirected network.

### 11.2. DSU Does Not Store Paths

DSU answers whether two vertices are in the same component, but it does not store a concrete path from u to v. If you need to print the sequence of intermediate machines or find a shortest path, you must use BFS, DFS, or an appropriate path-finding algorithm on the original graph.

## 12. Application 2: Cycle Detection in Undirected Graphs

When processing an edge (u, v) of an undirected graph:

- If `find(u) == find(v)`, both endpoints already belong to the same component. Adding this edge creates a cycle in the graph under consideration (assuming the edge is not a special case excluded by the problem definition).
- If they differ, the edge connects two components; call union to merge them.

~~~python
def has_cycle_undirected(n, edges):
    dsu = DisjointSet(n)

    for u, v in edges:
        if not dsu.union(u, v):
            return True

    return False
~~~

Example:

~~~python
assert has_cycle_undirected(
    3,
    [(0, 1), (1, 2), (2, 0)],
) is True

assert has_cycle_undirected(
    4,
    [(0, 1), (1, 2), (2, 3)],
) is False
~~~

DSU is well suited to undirected graphs when edges are processed incrementally. It does not directly detect directed cycles; directed cycle detection requires other algorithms such as DFS with color states or topological sorting.

## 13. Application 3: Kruskal's Minimum Spanning Tree Algorithm

Kruskal's algorithm finds a **minimum spanning tree (MST)** of a weighted undirected graph:

1. Sort edges in non-decreasing order of weight.
2. Initialize each vertex as its own component.
3. Iterate over edges in sorted order.
4. If the two endpoints are in different components, add the edge to the MST and union the two components.
5. Stop once n−1 edges have been chosen if the graph is connected.

~~~python
def kruskal(n, edges):
    # edges consists of tuples (weight, u, v).
    edges = sorted(edges)
    dsu = DisjointSet(n)

    mst = []
    total_weight = 0

    for weight, u, v in edges:
        if dsu.union(u, v):
            mst.append((u, v, weight))
            total_weight += weight

            if len(mst) == n - 1:
                break

    return mst, total_weight
~~~

In Kruskal's algorithm, `union` returns True if the edge connects two different components. If it returns False, the edge forms a cycle with already chosen edges and is skipped.

### 13.1. Example

~~~python
edges = [
    (1, 0, 1),
    (4, 0, 2),
    (2, 1, 2),
    (5, 1, 3),
    (3, 2, 3),
]

mst, total = kruskal(4, edges)

assert total == 6
assert len(mst) == 3
~~~

The chosen edges have weights 1, 2, and 3, summing to 6. DSU makes checking whether adding an edge connects two different components very fast.

Kruskal's complexity is mainly edge sorting at O(E log E); DSU operations over E edges take O(E α(V)) amortized. For large graphs, the sorting step usually dominates.

## 14. DSU vs. BFS/DFS and Other Structures

| Need | DSU | BFS/DFS |
| --- | --- | --- |
| Add an undirected edge | Union two components | Update the graph |
| Ask whether two vertices are connected after many edge additions | Very well suited | May require re-traversing the graph |
| Find a concrete path | Not directly supported | Yes |
| Find an unweighted shortest path | No | BFS |
| Split/delete edges while maintaining connectivity | Not supported by basic DSU | Can re-run or use specialized dynamic structures |
| Handle directed graphs | Does not model reachability | DFS/BFS are appropriate |

If the graph is static and you only need to find all connected components once, BFS/DFS is a natural choice at O(V+E). If edges are added continuously and interleaved with many connectivity queries, DSU is usually more efficient because each operation has nearly constant amortized cost.

DSU and BFS/DFS solve different questions. DSU excels at **component-level connectivity**, but does not replace graph traversal algorithms when paths, distances, or directed reachability are needed.

## 15. Time and Space Complexity

Let n be the number of elements and m be the total number of operations after initialization.

### 15.1. Without Optimization

If roots are always attached in an arbitrary direction, trees can reach height O(n). Then find can be O(n) worst-case; a long sequence of operations can become very slow.

### 15.2. Union by Size/Rank Only

Union by size/rank guarantees tree height O(log n). Therefore:

- `find`: O(log n) worst-case.
- `union`: O(log n) worst-case because it performs a couple of finds.
- `connected`: O(log n) worst-case for two finds, still O(log n).

### 15.3. Combining Union by Size/Rank and Path Compression

When using both techniques, a sequence of m operations on n elements has total time:

\[
O(m\alpha(n))
\]

excluding the O(n) initialization cost. \(\alpha(n)\) is the **inverse Ackermann function**, which grows extremely slowly; for all practical data sizes typically encountered, this value is very small.

This should be understood as the **amortized complexity of a sequence of operations**, not a guarantee that every individual `find` call always takes exact O(1). A single operation may still traverse several links, but total cost across the entire sequence is tightly bounded.

### 15.4. Summary Table

| Operation | Naive DSU | Union by size/rank | Size/rank + path compression |
| --- | --- | --- | --- |
| Initialize n elements | O(n) | O(n) | O(n) |
| Find | O(n) worst-case | O(log n) worst-case | O(α(n)) amortized |
| Union | O(n) worst-case | O(log n) worst-case | O(α(n)) amortized |
| Connected | O(n) worst-case | O(log n) worst-case | O(α(n)) amortized |
| Space | O(n) | O(n) | O(n) |

The table uses general bounds and does not include external application costs such as sorting edges in Kruskal's algorithm or storing a graph's adjacency list.

### 15.5. Space

Basic DSU uses two arrays—`parent` and `size` or `rank`—each O(n). Thus auxiliary space is O(n). There is no need to store full member lists per group to perform find/union.

## 16. Important Limitations of DSU

DSU is optimized for **merging**, not for every possible change to a partition.

### 16.1. No Direct Support for Splitting Groups

Suppose:

~~~text
Before:
{A, B, C, D}

Want to remove relation B—C to split into:
{A, B} and {C, D}
~~~

Basic DSU does not know which parent link corresponds to edge B—C in the original graph. The parent tree is only an internal representation, not an edge list of the graph.

Path compression also alters many parent pointers, so you cannot "reverse the most recent union" by simply tweaking a single link.

If you need to delete edges and maintain dynamic connectivity, you must use specialized dynamic connectivity algorithms, offline processing with rollback DSU in certain problems, or more complex dynamic graph structures.

### 16.2. Does Not Store Paths or Original Graph Structure

After unioning pairs of elements, DSU only keeps component membership. It does not store:

- Which edge connected two elements.
- How many paths exist between two vertices.
- Which path is shortest.
- Geometric structure or edge ordering.

If that information is needed, you must store the graph or appropriate metadata separately.

### 16.3. Components Do Not Mean Directed Reachability

DSU models equivalence relations, especially undirected connectivity. Reachability in a directed graph is not symmetric: A may reach B without B reaching A. Basic DSU cannot answer directed reachability.

### 16.4. Only Adds Relations, Never Automatically Removes Them

Once two groups have been unioned, DSU treats them as one group until the structure is reinitialized or another algorithm is used. This is a core design assumption, not a minor flaw fixable with a simple undo after path compression.

## 17. Extension: Storing Extra Information per Component

DSU can maintain metadata at the root. When two roots merge, we combine their corresponding metadata.

For example, `size[root]` already stores the number of elements in the group. Other metadata can include:

- Total weight of the component.
- Minimum/maximum value.
- Number of edges added to the component.
- Count of vertices of a certain type.
- A flag indicating whether the component has a certain property.

General rules:

1. Only read metadata at the root.
2. When unioning two roots, pick the new root by size/rank.
3. Merge the attached root's metadata into the remaining root.
4. Do not update metadata for every node in the group.

Some advanced problems use **weighted DSU** to store differences/relations between a node and its parent, or DSU with parity to check bipartiteness in edge-addition models. These are variants with extra invariants; do not apply basic DSU formulas while ignoring metadata along paths.

## 18. Common Conceptual Mistakes

**Mistake 1 — Thinking DSU stores full member lists.** Basic DSU stores a parent forest and finds representatives; group lists are only constructed when needed.

**Mistake 2 — Calling union on two nodes and linking them directly.** You must find roots first and link root to root to preserve the forest structure.

**Mistake 3 — Thinking the representative is the smallest element.** The root is chosen by the union policy; it carries no business ordering meaning.

**Mistake 4 — Counting groups as the number of elements.** Each successful union decreases component count by one; unioning elements already in the same group does not.

**Mistake 5 — Omitting path compression.** Trees can still retain long paths; repeated finds waste time.

**Mistake 6 — Using path compression without controlling union.** Combine with union by size/rank for strong performance guarantees and straightforward analysis.

**Mistake 7 — Updating size at every node.** Only the root's size is meaningful; after union, update the new root.

**Mistake 8 — Treating rank as actual height.** After path compression, rank can exceed actual height; it is metadata for root selection.

**Mistake 9 — Letting repeated unions decrement component count.** If both roots are equal, union returns False and leaves the group count unchanged.

**Mistake 10 — Using DSU to find paths.** DSU only answers same-component queries; use BFS/DFS to reconstruct paths.

**Mistake 11 — Using DSU for directed graphs.** Undirected connectivity is an equivalence relation; directed reachability is not symmetric.

**Mistake 12 — Thinking an edge can be deleted by editing parent.** The parent forest is not the original graph; basic DSU does not support splitting components.

**Mistake 13 — Confusing amortized complexity with single-operation worst-case.** \(O(\alpha(n))\) describes the amortized cost over an optimized sequence of operations.

**Mistake 14 — Forgetting to register elements before find/union.** Every element must belong to the initialized universe; dynamic labels must be assigned an index and singleton first.

## 19. Practice Exercises with Answers

Use the element set:

\[
U=\{0,1,2,3,4,5\}.
\]

### Exercise 1 — Initial Partition

Immediately after `DisjointSet(6)`, how many groups are there?

**Answer:** 6 singleton groups: {0}, {1}, {2}, {3}, {4}, {5}.

### Exercise 2 — Merging Groups

Perform `union(0,1)`, `union(1,2)`, `union(3,4)`. How many components remain?

**Answer:** 3: {0,1,2}, {3,4}, {5}.

### Exercise 3 — Checking Connectivity

After the operations in Exercise 2, what do `connected(0,2)` and `connected(0,4)` return?

**Answer:** True and False.

### Exercise 4 — Repeated Union

Call `union(0,2)` when 0 and 2 are already in the same group. What happens?

**Answer:** Returns False; the partition and component count remain unchanged.

### Exercise 5 — Meaning of the Root

If `find(4)` returns 3, can we conclude the smallest element in the group is 3?

**Answer:** No. 3 is just the representative chosen by the union policy; the root may change after subsequent merges.

### Exercise 6 — Why Link Roots?

Why must `union(a,b)` call find before changing parent?

**Answer:** Because we must link the two trees representing the two groups. Arbitrarily linking two non-root nodes can break the partition structure or create invalid links.

### Exercise 7 — Union by Size

One tree has 3 elements and another has 8 elements. Under union by size, which tree's root should become the parent?

**Answer:** The root of the 8-element tree; the smaller tree is attached under the larger tree.

### Exercise 8 — Path Compression

Path E → D → C → A. After `find(E)` with full path compression, what will the parents of E, D, and C be?

**Answer:** All three point directly to A.

### Exercise 9 — Union by Size Height Bound

Why can a node's depth increase only O(log n) times under union by size?

**Answer:** Each time its depth increases, the size of the component containing it at least doubles. Size cannot exceed n, so the number of doublings is O(log n).

### Exercise 10 — Cycle Detection

An undirected graph has edges (0,1), (1,2), (2,0). Which edge causes DSU to detect a cycle?

**Answer:** When processing (2,0), both endpoints are already in the same component from the first two edges; union returns False and this edge forms a cycle.

### Exercise 11 — Kruskal

In Kruskal's algorithm, why add an edge only when `union(u,v)` returns True?

**Answer:** When the two endpoints are in different components, the edge connects them without creating a cycle. If union returns False, adding the edge would form a cycle in the forest of chosen edges.

### Exercise 12 — DSU or BFS?

A static graph needs the shortest path by edge count between two vertices. Is DSU sufficient?

**Answer:** No. DSU only answers same-component queries; BFS finds shortest paths in unweighted graphs.

### Exercise 13 — Edge Deletion

After unioning A and B, can we call `split(A,B)` to separate the two groups in basic DSU?

**Answer:** No. DSU does not store original edge relationships and does not support direct deletion/splitting. Another dynamic connectivity structure or algorithm is required.

### Exercise 14 — Complexity

Combining union by size and path compression, what is the total amortized time for m operations on n elements (excluding initialization cost)?

**Answer:** \(O(m\alpha(n))\). Initializing n elements takes O(n).

## 20. Workflow for Applying DSU

When facing a problem asking "do elements belong to the same group?", check:

1. **Universe:** What set of elements is managed? Fixed upfront or appearing dynamically?
2. **Relation:** Is the relation reflexive, symmetric, and transitive? If not, basic DSU may not fit.
3. **Updates:** Does the system only add relations/merge groups, or does it need to delete relations and split groups?
4. **Queries:** Do you only need same-component checks, group counts, and group sizes, or do you need concrete paths?
5. **Optimization:** Use union by size/rank combined with path compression.
6. **Metadata:** If size/sum/min/max is needed, store it at the root and merge on union.
7. **Complexity:** Distinguish amortized O(α(n)) from the worst-case bound of an individual call.
8. **Testing:** Include repeated unions, singletons, large groups, out-of-range labels, and component counts.
9. **Alternative algorithms:** Use BFS/DFS if paths are needed; use dynamic connectivity if edges must be deleted.
10. **Keep original data:** If path queries or graph reconstruction are needed, store edges/adjacency lists separately; DSU does not replace the graph.

## 21. Summary

**Disjoint Set Union** manages a partition of a set of elements into pairwise disjoint groups. The three foundational operations are:

- `make_set(x)`: create a singleton group containing x.
- `find(x)`: return the representative of the group containing x.
- `union(a,b)`: merge two groups if they are different.

DSU represents groups using a **forest of parent trees**. Each tree's root is its representative; two elements belong to the same group if and only if they share the same root. Union by size/rank keeps trees shallow, while path compression shortens paths during each find.

When combining both techniques, a sequence of m operations on n elements takes \(O(m\alpha(n))\) amortized time and O(n) space. DSU is especially well suited for incremental undirected connectivity, cycle detection, and Kruskal's algorithm.

Important limitations to remember: basic DSU **merges well but does not split groups**. It also does not store concrete paths or solve directed reachability. Choose DSU when the problem genuinely involves managing equivalence components that merge over time; choose BFS/DFS or other dynamic structures when queries are needed that a parent forest cannot answer.
