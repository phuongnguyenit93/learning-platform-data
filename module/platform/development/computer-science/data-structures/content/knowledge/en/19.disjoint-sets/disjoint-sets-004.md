# Basic Implementation with a Parent Array

## 1. The Problem: Tracking Elements Belonging to the Same Group

Suppose a system has elements numbered from 0 to n−1. Initially, each element is its own group. Over time, the system receives requests to **merge two groups** and **check whether two elements belong to the same group**.

For example, with 7 elements:

~~~text
Initially:
{0}  {1}  {2}  {3}  {4}  {5}  {6}

Merge group containing 0 with group containing 1:
{0,1}  {2}  {3}  {4}  {5}  {6}

Merge group containing 2 with group containing 3:
{0,1}  {2,3}  {4}  {5}  {6}
~~~

We need to answer questions such as:

- Do 0 and 1 belong to the same group?
- Do 0 and 3 belong to the same group?
- If we merge the group containing 1 with the group containing 2, what is the result?
- How many groups remain right now?

**Disjoint Set Union (DSU)**, also called **Union-Find**, is a data structure that maintains a partition into disjoint sets. It supports two primary operations:

- **Find(x):** find the representative of the set containing x.
- **Union(a,b):** merge the set containing a with the set containing b.

A basic implementation uses a **parent array**. Each element stores the index of its parent node in a forest of trees. This representation is simple, low-memory, and can be optimized very effectively using union by size/rank and path compression.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to choose the right structure. This lesson in the **Disjoint Sets** chapter focuses on representing DSU with a parent array and maintaining groups as merges occur.

After this lesson, you can:

1. Explain what problems DSU is used to solve.
2. Describe the parent array and the meaning of a root node.
3. Implement Find and Union from a parent array.
4. State the invariants guaranteeing that each tree accurately represents one set.
5. Analyze why attaching trees arbitrarily can produce long paths.
6. Optimize with union by size and path compression.
7. Implement connected, component size, and component count queries.
8. Identify when DSU is appropriate and when DSU cannot be used to split groups.

## 2. What Are Disjoint Sets?

**Disjoint sets** are a collection of non-overlapping subsets. If U is a set of elements, a partition of U consists of non-empty subsets such that:

1. Every element of U belongs to exactly one subset.
2. Two distinct subsets share no elements.
3. The union of all subsets equals U.

Example:

\[
U=\{0,1,2,3,4,5,6\}
\]

A valid partition:

\[
\{\{0,1,3\},\{2\},\{4,5\},\{6\}\}.
\]

These subsets are pairwise disjoint and contain all elements of U.

### 2.1. Equivalence Relation

Two elements are considered to be in the same group if they stand in an equivalence relation. This relation has three properties:

- **Reflexive:** x is in the same group as x itself.
- **Symmetric:** if x is in the same group as y, then y is in the same group as x.
- **Transitive:** if x is in the same group as y and y is in the same group as z, then x is in the same group as z.

DSU maintains these equivalence classes as merge operations occur. It does not care which sequence of operations formed a group; the structure only needs to answer whether two elements share the same representative.

### 2.2. Initially Each Element Is Its Own Set

For n elements numbered 0 to n−1, we initialize:

\[
parent[i]=i.
\]

Each element serves as its own parent and as the root of its own tree:

~~~text
0   1   2   3   4
|   |   |   |   |
0   1   2   3   4
~~~

Initial array:

\[
parent=[0,1,2,3,4].
\]

The initial number of connected components equals n.

## 3. The Parent Array Idea

DSU represents each set by a **rooted tree**. Each node points to its parent; the root points to itself.

Convention:

\[
\boxed{parent[x]=x\iff x\text{ is the root of the tree}.}
\]

Every element in the same set, by following parent links, will eventually reach the same root. That root is the **representative** of the set.

~~~text
One set:

          0
        /   \
       1     2
      /
     3

parent:
parent[0] = 0
parent[1] = 0
parent[2] = 0
parent[3] = 1
~~~

Here 0 is the representative. Element 3 does not point directly to 0; it points to 1, and 1 points to 0. Therefore, Find(3) must follow the path 3 → 1 → 0.

### 3.1. Why Use a Forest of Trees?

Each set is represented by a tree. Multiple sets form a **forest**:

~~~text
          0               4
        /   \             |
       1     2            5
      /                    \
     3                      6

Two roots 0 and 4 represent two different sets.
~~~

The forest does not store a full list of members at the root. Each node only needs one parent slot; to find the representative, we follow the parent chain.

### 3.2. The Representative Is Not a Special Business Element

The root is chosen by the algorithm, typically depending on union order and tree-attachment rules. It is not necessarily the smallest element, largest element, first created element, or an ID with business meaning.

If the application needs to display a stable group label, store that label separately at the root or in a lookup table. Do not assume the internal DSU representative remains fixed after merges.

## 4. Parent Array Invariants

A valid DSU must maintain these conditions:

1. Every index x has exactly one valid parent[x] value in the range 0..n−1.
2. A root satisfies parent[root] = root.
3. Following parent links from any node eventually reaches a root.
4. There are no multi-node cycles.
5. Two elements belong to the same set if and only if they have the same root.
6. Each tree in the forest corresponds to exactly one set of the partition.

~~~text
Valid:
    0 <- 1 <- 3
    ^
    2

Invalid:
    0 -> 1 -> 2 -> 0
    (cycle, no root)
~~~

The parent array does not need to store pointers to children. Therefore, we can find the root easily, while listing all members of a group is not as direct as using a member list.

## 5. The Find Operation: Finding the Representative

Find(x) starts at x and repeatedly moves to its parent until reaching a self-parenting node:

\[
while\ parent[x]\ne x:\quad x=parent[x].
\]

The final node is the root, which is also the representative of the set containing the initial element.

### 5.1. Example

With:

~~~text
parent[0] = 0
parent[1] = 0
parent[2] = 0
parent[3] = 1
~~~

Find the representative of 3:

1. 3 differs from parent[3] = 1, move to 1.
2. 1 differs from parent[1] = 0, move to 0.
3. 0 equals parent[0] = 0, stop.

Result:

\[
Find(3)=0.
\]

### 5.2. Find Does Not Modify the Partition

Find only determines the root. It does not merge two sets, split sets, or change which group any element belongs to.

In optimized versions with path compression, Find may alter parent links to shorten paths, yet **representatives and the partition remain unchanged**.

## 6. The Union Operation: Merging Two Sets

Union(a,b) must not blindly link a directly to b. First, find the representatives:

\[
ra=Find(a),\qquad rb=Find(b).
\]

- If ra = rb, the two elements already belong to the same set; no change is needed.
- If ra differs from rb, attach one root to the other root to merge the two trees.

With the simple rule of attaching rb under ra:

\[
parent[rb]=ra.
\]

### 6.1. Example

Initially:

~~~text
0     1     2     3
~~~

After Union(0,1):

~~~text
    0       2     3
    |
    1
~~~

After Union(2,3):

~~~text
    0       2
    |       |
    1       3
~~~

After Union(1,3), Find(1)=0 and Find(3)=2. Attach root 2 to root 0:

~~~text
        0
       / \
      1   2
           \
            3
~~~

Now Find(0), Find(1), Find(2), and Find(3) all return 0.

### 6.2. Union Merges by Roots

We do not have to attach node a directly to node b. Even if a and b lie deep inside two trees, only the roots of the two trees are linked. This ensures all members of both sets receive a single shared representative.

## 7. Basic Unoptimized Implementation

The first version makes the idea clear:

~~~python
class BasicDSU:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")
        self.parent = list(range(n))

    def find(self, x):
        if type(x) is not int or not 0 <= x < len(self.parent):
            raise IndexError("element out of DSU range")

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

Example:

~~~python
dsu = BasicDSU(5)
assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(1, 3)
assert dsu.connected(0, 2)
assert not dsu.connected(0, 4)
assert not dsu.union(0, 3)  # Already in the same set.
~~~

The union function returns True if the number of sets decreased by one, False if the two elements already belonged to the same set.

## 8. Why Can Arbitrary Root Attachment Be Slow?

The basic version always attaches root_b under root_a. If the union order is unfavorable, the tree can degenerate into a chain:

~~~text
Union(1,0):
1
|
0

Union(2,1):
2
|
1
|
0

Union(3,2):
3
|
2
|
1
|
0
~~~

After n−1 suitable merges, the maximum depth can be n−1. Then Find on a deep node must traverse O(n) links.

If m operations are performed on n elements, the worst-case time of the arbitrary-attachment version can reach O(mn) in a long sequence of operations. Thus, tree height must be controlled.

### 8.1. What Are the Costs of Find and Union?

- Find(x): O(h), where h is the depth of x.
- Union(a,b): two Finds plus an O(1) root attachment, so O(h).
- Space: O(n) for parent.

Complexity is not O(log n) without a rule that controls tree height.

## 9. Union by Size: Attaching the Smaller Tree Under the Larger Tree

To avoid tall trees, we maintain an extra `size` array. For each root r:

\[
size[r]=\text{number of elements in the set rooted at r}.
\]

When merging two trees:

- If size[ra] < size[rb], attach ra under rb.
- Otherwise, attach rb under ra.
- Update the new root's size to the sum of both sizes.

~~~text
Before:

  A                 B
 / \               /
x   y             z

size(A)=3, size(B)=2

After union(A,B):

      A
    / | \
   x  y  B
         /
        z
~~~

The smaller tree becomes a subtree of the larger tree. This limits the rate at which height grows.

### 9.1. Why Is Height Only O(log n)?

Consider an element x. The depth of x increases only when **the root of the tree containing x** is attached under another root. Because we always attach the smaller tree into the larger tree, every time the depth of x increases:

- The size of the set containing x before attachment is s.
- The tree it attaches to has size at least s.
- The new set size is at least 2s.

Since the total number of elements cannot exceed n, a node's depth increases at most:

\[
\boxed{\lfloor\log_2 n\rfloor.}
\]

Therefore, with union by size but without path compression yet:

- Find: O(log n) in the worst case.
- Union: O(log n) due to two Finds.
- Space: O(n) for parent and size.

### 9.2. Size of Non-Root Nodes

After attaching root rb under ra, size[rb] is no longer used to represent the size of a separate set. We only read size at **current roots**. Hence there is no need to update size for internal nodes inside the tree.

## 10. Union by Rank: Another Way to Control Height

Instead of storing size, we can store **rank**:

- Initially rank[x] = 0.
- When two roots have different ranks, attach the lower-rank root under the higher-rank root.
- When two roots have equal rank, pick one root as parent and increment that root's rank by 1.

~~~text
rank(A)=2             rank(B)=1
    A                     B
   / \                   /
  x   y                 z

Union(A,B):
    A
  / | \
 x  y  B
       /
      z

rank(A) remains 2
~~~

If the two ranks are equal:

~~~text
rank(A)=1          rank(B)=1
    A                  B
    |                  |
    x                  y

Attach B under A:
       A
      / \
     x   B
         |
         y

rank(A)=2
~~~

Rank is a **structural upper bound** on height during union by rank. After path compression shortens paths, rank no longer necessarily equals the actual height. Do not decrease rank after compression.

Union by size and union by rank are two common alternative strategies. An implementation usually picks one of the two; there is no need to store both size and rank without a specific reason.

## 11. Path Compression: Shortening Paths During Find

Union by size/rank bounds height. **Path compression** further optimizes by pointing nodes along the Find path straight to the root.

Before Find(4):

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

After Find(4) with path compression:

~~~text
       0
    /  |  |  \
   1   2  3   4
~~~

Nodes 1, 2, 3, and 4 on the path are connected directly to root 0. Subsequent Finds on those nodes take only one step.

### 11.1. Recursive Formula

If parent[x] is not x itself:

\[
parent[x]\leftarrow Find(parent[x]).
\]

After the call, parent[x] points directly to the root. Concise recursive code:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

### 11.2. Two Iterative Passes, No Recursion Needed

To avoid recursive call depth, we can:

1. Walk up to find the root.
2. Walk from x to the root again, setting each node's parent to the root.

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

This approach is easy to use in general implementations and does not depend on a language's recursion limit.

### 11.3. Path Compression Does Not Change Groups

Before compression, the path from x to the root goes through some intermediate nodes. After compression, the path is shorter, yet it still ends at **the same root**. Therefore:

- Find returns the same representative.
- connected(a,b) preserves its result.
- No set is merged or split solely because of compression.
- The parent array changes shape, while the partition stays unchanged.

## 12. Combining Union by Size and Path Compression

This is the standard DSU implementation:

- **Union by size:** prevents trees from growing too tall too quickly.
- **Path compression:** flattens visited paths.

When used together, a sequence of m Find/Union operations on n elements has nearly linear complexity:

\[
O(m\,\alpha(n)),
\]

aside from O(n) initialization. The function \(\alpha(n)\) is the **inverse Ackermann function**, which grows extremely slowly; for practical data sizes, it typically does not exceed a very small value.

Do not state that every operation is always O(1) in all models. The accurate phrasing is **O(α(n)) amortized** when using union by size/rank and path compression.

## 13. Complete DSU Implementation in Python

The class below uses:

- parent: parent of each node.
- size: set size at roots.
- components: current number of sets.
- Two-pass iterative Find for path compression.
- Union by size.

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def _check(self, x):
        if type(x) is not int or not 0 <= x < len(self.parent):
            raise IndexError("element out of DSU range")

    def find(self, x):
        self._check(x)

        # Pass 1: find the root.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Pass 2: compress the entire path to the root.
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

        # The smaller set's root becomes a child of the larger set's root.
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

    def component_count(self):
        return self.components
~~~

### 13.1. Usage

~~~python
dsu = DisjointSet(7)

assert dsu.component_count() == 7
assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(1, 2)
assert dsu.union(4, 5)
assert dsu.union(5, 6)

assert dsu.component_count() == 2
assert dsu.connected(0, 3)
assert dsu.connected(4, 6)
assert not dsu.connected(0, 6)

assert dsu.component_size(1) == 4
assert dsu.component_size(5) == 3
assert not dsu.union(0, 3)  # Both elements already in the same set.
assert dsu.component_count() == 2
~~~

### 13.2. Why Is Size Only Updated at the New Root?

When attaching root_b under root_a:

\[
size[root_a]\leftarrow size[root_a]+size[root_b].
\]

Other nodes do not change sets. size[root_b] may still hold its old value in the array, but root_b is no longer a root, so it must not be read as the size of an active component. component_size always calls Find first to get the right root.

## 14. Tracking Component Count and Listing Groups

Initially there are n components. Each successful Union merges two components into one, so the component count decreases by exactly 1:

\[
components\leftarrow components-1.
\]

If Union(a,b) returns False because the two elements are already in the same set, the component count stays unchanged.

### 14.1. Listing Current Groups

The parent array does not directly store a member list at each root. If you need to output the groups, you can iterate over every element, find its root, and group them into a dictionary:

~~~python
def groups(dsu):
    result = {}
    for x in range(len(dsu.parent)):
        root = dsu.find(x)
        result.setdefault(root, []).append(x)
    return result


dsu = DisjointSet(7)
dsu.union(0, 1)
dsu.union(2, 3)
dsu.union(1, 2)
dsu.union(4, 5)
dsu.union(5, 6)

actual = groups(dsu)
assert sorted(sorted(members) for members in actual.values()) == [
    [0, 1, 2, 3],
    [4, 5, 6],
]
~~~

Listing takes O(n α(n)) amortized time when using an optimized DSU, plus O(n) space for the result. If the application frequently needs to iterate over members of a group, an auxiliary structure may be required; the parent array itself is optimized for Find/Union rather than enumeration.

### 14.2. Counting Connected Components in a Graph

For an undirected graph with n vertices, each vertex starts as its own component. For each edge (u,v), call Union(u,v). After processing all edges:

- Two vertices are in the same component when Find(u) = Find(v).
- The number of connected components is component_count.

DSU does not need to store the entire edge list after processing if the goal is solely connected components. If you need to find paths, traverse neighbors, or compute distances, an adjacency list/matrix or another graph structure is still needed.

## 15. Checking DSU Invariants

When debugging, you can verify:

- Every parent is within the index bounds.
- Following parent from each node eventually reaches a root.
- The number of roots equals component_count.
- The sum of sizes at roots equals n.
- Each element is counted toward exactly one root.

A simple verification function for a union-by-size implementation:

~~~python
def validate_dsu(dsu):
    n = len(dsu.parent)
    root_sizes = {}

    for x in range(n):
        seen = set()
        node = x
        while dsu.parent[node] != node:
            if node in seen:
                raise AssertionError("parent array contains a cycle")
            seen.add(node)
            parent = dsu.parent[node]
            if not 0 <= parent < n:
                raise AssertionError("parent out of bounds")
            node = parent

        root_sizes[node] = root_sizes.get(node, 0) + 1

    roots = {
        i for i, parent in enumerate(dsu.parent)
        if i == parent
    }
    if roots != set(root_sizes):
        raise AssertionError("root set mismatch")
    if len(roots) != dsu.components:
        raise AssertionError("incorrect component_count")
    if sum(root_sizes.values()) != n:
        raise AssertionError("element count mismatch")

    for root, actual_size in root_sizes.items():
        if dsu.size[root] != actual_size:
            raise AssertionError("incorrect size at root")
    return True


assert validate_dsu(dsu)
~~~

This function intentionally avoids calling Find so path compression does not hide the original parent shape while debugging. It uses a per-path set and is suitable for small tests; it does not need to run in production code paths.

## 16. Full Walkthrough: Simulating Each Union

Consider 7 elements using union by size. When two sets have equal size, the implementation selects the root of the first argument as the new root.

### 16.1. Initial State

~~~text
parent = [0, 1, 2, 3, 4, 5, 6]
size   = [1, 1, 1, 1, 1, 1, 1]
components = 7
~~~

### 16.2. Union(0,1)

Both sets have size 1. Attach root 1 under root 0:

~~~text
parent = [0, 0, 2, 3, 4, 5, 6]
size   = [2, 1, 1, 1, 1, 1, 1]
components = 6
~~~

### 16.3. Union(2,3)

Attach 3 under 2:

~~~text
parent = [0, 0, 2, 2, 4, 5, 6]
size   = [2, 1, 2, 1, 1, 1, 1]
components = 5
~~~

### 16.4. Union(1,2)

Find(1)=0; Find(2)=2. The two sets have equal size, so attach 2 under 0:

~~~text
          0
        /   \
       1     2
             |
             3

parent = [0, 0, 0, 2, 4, 5, 6]
size   = [4, 1, 2, 1, 1, 1, 1]
components = 4
~~~

Notice parent[3] is still 2. Find(3) has not been called since this operation, so path compression has not altered it yet.

### 16.5. Union(4,5) and Union(5,6)

~~~text
parent = [0, 0, 0, 2, 4, 4, 4]
size   = [4, 1, 2, 1, 3, 1, 1]
components = 2
~~~

The two current components are:

\[
\{0,1,2,3\},\qquad\{4,5,6\}.
\]

### 16.6. Find(3)

Before Find:

\[
3\rightarrow2\rightarrow0.
\]

After Find with path compression:

~~~text
parent = [0, 0, 0, 0, 4, 4, 4]
~~~

The partition remains the same two sets; only the path from 3 to the root is shorter.

## 17. Complexity

Let n be the number of elements and m be the total number of Find/Union operations after initialization.

| Implementation | Find | Union | Notes |
| --- | --- | --- | --- |
| Arbitrary attachment, no compression | O(n) worst-case | O(n) worst-case | Tree can become a chain |
| Union by size/rank | O(log n) worst-case | O(log n) worst-case | Height bounded logarithmically |
| Path compression + union by size/rank | O(α(n)) amortized | O(α(n)) amortized | Very fast in practice |

Initializing parent and size:

\[
O(n)\text{ time},\qquad O(n)\text{ space}.
\]

With m subsequent operations, the total amortized cost of optimized DSU:

\[
\boxed{O(n+m\alpha(n)).}
\]

The function \(\alpha(n)\) is the inverse Ackermann function. It grows so slowly that for all commonly encountered data sizes, the actual iteration count is tiny. Still, it remains an asymptotic function and should not be replaced by an absolute O(1) in formal analysis.

### 17.1. Comparing Parent Array with Member Lists

Another simple approach stores a list of members for each group. When merging, you must move members from one group to the other or relabel many elements. The cost can be O(n) for a single merge.

A parent array with union by size and path compression avoids moving members individually. We simply link two roots and shorten Find paths on access.

## 18. Which Problems Use DSU?

### 18.1. Connected Components in Undirected Graphs

When receiving a new edge (u,v), Union(u,v) tells whether the two endpoints are already in the same component. After processing all edges, DSU groups vertices by connectivity.

### 18.2. Kruskal's Minimum Spanning Tree

Kruskal processes edges in increasing weight order:

1. Take the lightest unexamined edge (u,v).
2. If Find(u) differs from Find(v), add the edge to the spanning tree and Union(u,v).
3. If the two roots are the same, discard the edge because it forms a cycle in the forest under construction.
4. Stop when n−1 edges have been selected or no edges remain.

DSU makes checking whether two vertices are already connected very fast. It does not sort edges itself; sorting edges beforehand is still required.

### 18.3. Grouping Accounts or Devices

If the system determines that two accounts belong to the same person or two devices belong to the same cluster, Union can merge groups as new evidence arrives. Find checks whether two IDs currently belong to the same group.

### 18.4. Incremental Network Connectivity

When connections are only added, DSU can maintain the count of network clusters and answer whether two machines are connected. Each new connection simply Unions its two endpoints.

## 19. DSU Is Not a General-Purpose Graph Structure

DSU answers **whether two elements belong to the same merged component**. It does not store concrete paths or individual edges.

| Question | Can DSU answer directly? |
| --- | --- |
| Are two vertices in the same connected component? | Yes |
| How many components are there? | Yes, if tracking components |
| How many elements are in a vertex's component? | Yes, if storing size |
| Shortest path between two vertices? | No |
| List neighbors of a vertex? | No |
| Detect directed cycles? | No |
| Delete an edge and split components? | Not directly supported |

If you need BFS/DFS, shortest paths, topological sort, or edge listing, use an appropriate graph structure. DSU can complement an adjacency list, but does not replace it.

## 20. Important Limitation: DSU Only Supports Merging

Standard DSU operations cause sets to **grow monotonically**:

- Initially there are n singleton sets.
- Union only decreases or preserves the number of sets.
- Find does not alter the partition.

Standard DSU does not support inverse operations such as:

- Removing an element from a set.
- Splitting a set into two sets.
- Deleting an arbitrary edge from a graph and recomputing connected components in near-DSU time.

Example:

~~~text
Before:
{0, 1, 2, 3}

Want to split into:
{0, 1} and {2, 3}
~~~

The current parent array alone lacks the information to know which Union operation created that relationship and which link must be undone.

### 20.1. If Rollback Is Needed

A **Rollback DSU** variant can record changes to parent/size/components on a stack to undo them in reverse order. It typically omits path compression because compression modifies multiple parents in one Find, making logging and rollback more complex; instead it uses union by size/rank to keep height O(log n).

Rollback DSU is useful for some offline time-based connectivity problems, but it is a specialized variant rather than a direct delete operation of basic DSU.

## 21. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Linking a directly to b without Finding roots | Can corrupt structure or attach mid-tree nodes wrongly | Always find root_a/root_b first |
| Thinking parent[x] is always the representative | Intermediate nodes are not roots | Only roots satisfy parent[root] = root |
| Not checking if both roots are already equal | Redundant merge and wrong decrement of component_count | If root_a == root_b, return False |
| Attaching small under large but comparing regular node sizes | Tree can lose its height bound | Only read size at roots |
| Not updating size at the new root | component_size returns wrong value | Add the two roots' sizes on successful Union |
| Updating size at every node | Unnecessary work | Only the active root's size is meaningful |
| Path compression forgetting to save next parent | Loses path before finishing compression | Save old parent before setting root |
| Calling Find and expecting parent array not to change | Compression can modify parent | Distinguish representation changes from partition changes |
| Treating representative as a stable ID | Group ID can change across unions | Store business labels separately |
| Using DSU for shortest paths | DSU does not store paths | Use BFS, Dijkstra, or suitable graph algorithm |
| Needing edge deletion but using regular DSU | Cannot split components directly | Consider offline/rollback or dynamic connectivity structures |

## 22. Practice Exercises and Hints

### Exercise 1 — Initializing Parent

Initialize DSU for 6 elements numbered 0 to 5. What are the initial parent array and component count?

**Hint:** parent = [0,1,2,3,4,5], components = 6.

### Exercise 2 — Finding Representative

Given parent = [0,0,1,2,4], what does Find(3) return?

**Hint:** 3 → 2 → 1 → 0, so the representative is 0.

### Exercise 3 — Unioning Two Sets

Initially 4 separate elements. Call Union(0,1), Union(2,3), Union(1,2). How many components remain?

**Hint:** 4 → 3 → 2 → 1; one component remains.

### Exercise 4 — Repeated Union

If Find(a) = Find(b), what should Union(a,b) return and how does components change?

**Hint:** Return False; components stays unchanged.

### Exercise 5 — Non-Root Parent

Given 5 → 3 → 1 → 1, parent[5] is 3. What is the representative of 5?

**Hint:** 1; must follow links to the self-parenting node.

### Exercise 6 — Parent Cycle

Why is parent[0]=1, parent[1]=2, parent[2]=0 an invalid state?

**Hint:** It forms cycle 0→1→2→0, with no self-pointing root node.

### Exercise 7 — Union by Size

Two trees have sizes 3 and 7. Which tree's root should become the parent?

**Hint:** The root of the size-7 tree; attach the smaller tree under the larger tree.

### Exercise 8 — Proof of Logarithmic Height

Why does the size of an element's set at least double every time its depth increases under union by size?

**Hint:** The tree containing that element is smaller than or equal to the tree it attaches to; the new total is at least twice the old size.

### Exercise 9 — Path Compression

Given path 6→4→2→0, after Find(6) with full path compression, what are parent[6], parent[4], and parent[2]?

**Hint:** All three point directly to 0.

### Exercise 10 — Component Size

After several unions, Find(5)=2 and size[2]=4. What does component_size(5) return?

**Hint:** 4; size is only read at root Find(5).

### Exercise 11 — Counting Components

A DSU has 12 elements. There are 8 successful Unions and 3 failed Unions. How many components remain?

**Hint:** 12−8=4; failed Unions do not decrease the component count.

### Exercise 12 — Basic Complexity

Without union by size/rank or path compression, how large can Find depth be?

**Hint:** O(n), if the parent forest forms a chain.

### Exercise 13 — Union by Rank

Two roots have rank 2 and rank 4. Which root becomes the parent? Does the new root's rank increase?

**Hint:** Rank 4 becomes parent; rank does not increase because the two ranks are unequal.

### Exercise 14 — Rank After Compression

Path compression reduces actual height. Should rank be decreased accordingly?

**Hint:** No; rank is metadata serving the union by rank rule, no longer actual height after compression.

### Exercise 15 — Undirected Graph

There are 5 vertices and edges (0,1), (1,2), (3,4). After Unioning each edge, how many components are there?

**Hint:** Two components: {0,1,2} and {3,4}.

### Exercise 16 — Kruskal

In Kruskal's algorithm, why skip edge (u,v) if Find(u)=Find(v)?

**Hint:** Both endpoints are already connected in the current forest; adding the edge would form a cycle.

### Exercise 17 — DSU and Shortest Path

If two vertices are in the same DSU component, can you ask DSU for the shortest path length?

**Hint:** No; DSU only answers same-component queries and stores neither edges nor paths.

### Exercise 18 — Listing Members

Why isn't listing every element in a group a standard O(α(n)) DSU operation?

**Hint:** The parent array only points upward to parents; listing requires scanning elements and finding roots, taking at least O(n) to examine all elements.

### Exercise 19 — Splitting Sets

A component {0,1,2,3} needs to split into {0,1} and {2,3}. Why doesn't basic Union-Find support this?

**Hint:** DSU only stores the current forest and only supports merging; it does not record enough history to split an arbitrary union.

### Exercise 20 — Implementation and Testing

Write a DSU class with parent, size, components, Find with path compression, and Union by size. Check invariants after every union.

**Hint:** Use validate_dsu, confirming the number of roots equals components and the sum of sizes at roots equals n.

## 23. Checklist and Summary

When implementing DSU with a parent array, check:

1. **Element range:** are input indices within 0..n−1?
2. **Initialization:** parent[i] = i and size[i] = 1?
3. **Root:** do only root nodes have parent[root] = root?
4. **Find:** does it walk all the way to the root instead of reading parent[x] once?
5. **Union:** does it find both roots before linking?
6. **Same set:** if both roots are equal, does it avoid merging and decrementing components?
7. **Union by size/rank:** is the smaller tree attached under the larger tree?
8. **Path compression:** is the old path preserved before writing the new parent?
9. **Size:** is it updated only at the new root?
10. **Component count:** does it decrement only on a successful Union?
11. **Representative:** are you avoiding treating the internal root as a stable business ID?
12. **Limitations:** do you remember standard DSU does not support split/delete?
13. **Graph:** are you using an adjacency list if paths or neighbors are needed?
14. **Testing:** have you tested repeated unions, deep chains, n=0, n=1, and out-of-range indices?

### Key Points to Remember

- DSU maintains a partition into disjoint sets.
- Each set is a tree in a forest; the root points to itself and is the representative.
- Find follows parent links to the root; Union links two distinct roots.
- Arbitrary root attachment can create O(n)-tall trees.
- Union by size/rank bounds height to O(log n).
- Path compression shortens Find paths without changing the partition.
- Combining union by size/rank and path compression gives O(α(n)) amortized per operation.
- The parent array does not store graph paths and standard DSU does not support splitting sets.

**Conclusion:** Implementing DSU with a parent array represents each set as a rooted tree in a forest. Find locates the representative by following parent links; Union merges two trees by linking roots. The basic version is very easy to understand but can produce long paths. Union by size/rank and path compression keep trees shallow, giving operation sequences nearly constant amortized cost. DSU is especially useful for incremental connectivity and Kruskal's algorithm, provided the problem only needs merging and same-group queries rather than set splitting or path queries.
