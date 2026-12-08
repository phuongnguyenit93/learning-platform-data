# Amortized Cost with the Inverse Ackermann Function

**Disjoint Set Union (DSU)**, also known as *Union-Find*, manages elements partitioned into non-overlapping sets. The two core operations are finding the representative of a set (find) and merging two sets (union). When combining **union by rank** (or union by size) with **path compression**, a sequence of operations has nearly constant amortized cost: O(α(n)) per operation, where α is the inverse Ackermann function.

This result is particularly notable because the Ackermann function grows so rapidly that its inverse grows extraordinarily slowly. For all data sizes encountered in practice, α(n) is just a small integer. However, O(α(n)) is an **amortized guarantee over the entire sequence of operations**, which does not mean every single find takes O(1) in the worst case.

This lesson explains why DSU's two optimizations work well together, how α(n) is defined, what amortized analysis means, and how to implement iterative path compression with union by rank.

After this lesson, you can:

1. Describe the forest of trees that DSU uses to represent sets.
2. Explain which invariants union by rank and path compression preserve.
3. Distinguish O(log n) tree height from O(α(n)) amortized cost.
4. Understand the fast-growing Ackermann function and α(n) as its very slowly growing inverse.
5. State the total bound O((n+q) α(n)) for n elements and q find/union operations.
6. Distinguish an amortized bound from the worst-case cost of an individual operation.
7. Implement DSU and apply it to connected components or Kruskal's algorithm.

## 1. DSU Manages Disjoint Sets

Suppose there are n elements. Initially, each element lies in its own set:

\[
\{0\},\{1\},\ldots,\{n-1\}.
\]

DSU supports two operations:

- **Find(x):** returns the representative of the set containing x.
- **Union(x, y):** merges the two sets containing x and y; if they are already in the same set, no change is needed.

In a forest-of-trees implementation, each set is a rooted tree. Every node stores a parent pointer; a root points to itself. The representative of a set is its root.

Example:

~~~text
Initially:

0    1    2    3    4

After union(0, 1), union(2, 3):

  0       2       4
  |       |
  1       3

Sets: {0, 1}, {2, 3}, {4}
~~~

If we call find(1), we follow parent from 1 to 0 and get representative 0. If we call union(1, 3), we find both roots and attach one root to the other.

### Basic Invariants

1. Parent pointers form a **forest of rooted trees**, with no cycles.
2. Every root points to itself: parent[root] == root.
3. Every element belongs to exactly one tree, corresponding to one set.
4. Two elements are in the same set if and only if find(x) == find(y).
5. Union only links two distinct roots; it never links two arbitrary nodes.

These invariants form the foundation for analyzing tree height and the cost of find.

## 2. How Basic find and union Work

### Find Without Path Compression

The basic version walks from x through parent pointers until reaching a root:

~~~text
find(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

If the path from x to the root has k edges, the operation takes O(k) time. On a tree of height h, find takes O(h).

### Union Without a Root-Selection Strategy

~~~text
union(x, y):
    rx = find(x)
    ry = find(y)
    if rx != ry:
        parent[rx] = ry
~~~

If we always attach the first root to the second without considering size or rank, unions can form a long path:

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

Then find(0) must traverse many parent pointers and can take O(n). DSU needs two cooperating techniques to avoid this situation:

- **Union by rank/size** restricts height when attaching two trees.
- **Path compression** shortens paths when finding representatives.

## 3. Union by Rank

Each root has a rank value, initially 0. Rank is a quantity used to decide which tree should become a child of the other. It is **not necessarily the actual height** after path compression has occurred.

When merging two roots:

- If root A's rank is less than B's rank, attach A to B.
- If root B's rank is less than A's rank, attach B to A.
- If both ranks are equal, choose one root as parent, make the other a child, and increment the parent root's rank by 1.

Pseudocode:

~~~text
union(x, y):
    rx = find(x)
    ry = find(y)

    if rx == ry:
        return false

    if rank[rx] < rank[ry]:
        parent[rx] = ry
    else if rank[rx] > rank[ry]:
        parent[ry] = rx
    else:
        parent[ry] = rx
        rank[rx] = rank[rx] + 1

    return true
~~~

### Why Does Rank Bound Tree Height?

We prove that a root of rank r represents at least 2^r elements:

- Initially each tree has one element, rank 0; 1=2^0.
- A root's rank increases only when merging two trees of the same rank r.
- Each such tree has at least 2^r elements. When joined, the new tree has at least 2^(r+1) elements and new rank r+1.

Therefore:

\[
2^{rank(root)}\le size(root)\le n.
\]

Which implies:

\[
rank(root)\le \lfloor\log_2 n\rfloor.
\]

With union by rank, tree height does not exceed O(log n) even without path compression. Hence a single find call has O(log n) worst-case under the union by rank strategy.

### Rank Is Not Exact Height

Path compression can pull many nodes closer to the root without reducing rank. Thus, rank is a **structural upper bound** maintained across unions, not a measurement of current height. When a node becomes a child, its parent's rank is always greater than its own rank; path compression only changes parent to an ancestor of even higher rank, so this relationship stays true.

## 4. Union by Size Is an Alternative

Instead of storing rank, we can store tree size at the root:

- Attach the smaller tree to the larger tree.
- Update the size of the root receiving more elements.
- Sizes at non-root nodes may be stale; only read size at roots.

Pseudocode:

~~~text
union(x, y):
    rx = find(x)
    ry = find(y)
    if rx == ry:
        return false

    if size[rx] < size[ry]:
        swap rx and ry

    parent[ry] = rx
    size[rx] = size[rx] + size[ry]
    return true
~~~

The height argument is similar: every time a node is pushed down one level, the tree containing it must have been attached to a tree of at least equal size. The size of the set containing that node therefore at least doubles. A node cannot increase depth more than floor(log₂ n) times.

Union by rank and union by size are **two interchangeable policies** for choosing roots. Both combine well with path compression and yield the inverse Ackermann amortized bound. There is no need to use both rank and size simultaneously for the standard guarantee.

## 5. Path Compression

Path compression is performed inside find. Once the root is found, we change the parent of nodes along the path so they point straight to the root.

Before calling find(4):

~~~text
    0  (root)
    |
    1
    |
    2
    |
    3
    |
    4
~~~

After find(4) with full path compression:

~~~text
       0  (root)
    /  |  |  \
   1   2  3   4
~~~

The next find on 1, 2, 3, or 4 takes only one step to reach the root.

### Recursive Implementation

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

As recursion unwinds, each node along the path is updated to point directly to the root.

### Two-Pass Iterative Implementation

~~~text
find(x):
    root = x
    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next_node = parent[x]
        parent[x] = root
        x = next_node

    return root
~~~

The first pass finds the root. The second pass compresses the entire path. The iterative approach avoids a recursion stack and is often convenient in environments with limited call stack depth.

### Does Path Compression Change Sets?

No. Path compression only changes how nodes point toward the root; it never links two distinct trees and never detaches an element from a set. The representative of every node along the path remains the exact same root before and after find.

## 6. Combining the Two Optimizations

Union by rank keeps trees from getting too tall during merges; path compression makes previously traversed paths shorter. The two techniques solve two different problems:

| Technique | When it runs | Main effect |
| --- | --- | --- |
| Union by rank | When union links two roots | Avoids creating unnecessarily tall trees |
| Union by size | When union links two roots | Puts smaller tree under larger tree |
| Path compression | When find traverses parent pointers | Flattens the recently accessed path |

Example of a sequence of operations:

~~~text
1. union(0, 1)
2. union(2, 3)
3. union(0, 2)
4. union(4, 5)
5. union(0, 4)
6. find(3)
7. find(5)
~~~

The unions select roots based on rank. When find(3) or find(5) traverses intermediate nodes, path compression shortens the links. Subsequent queries in the same set can traverse fewer nodes.

### Invariant of Increasing Rank Along Parent Pointers

With union by rank:

- If x is not a root, rank[x] < rank[parent[x]].
- During path compression, x's new parent is an ancestor with rank greater than rank[x].
- A node's rank never decreases and only increases at a root when merging two trees of equal rank.

This invariant is an important piece of the amortized proof. Parent pointers walk through strictly increasing rank levels; path compression makes it hard for a node to be traversed repeatedly within the same level.

## 7. The Fast-Growing Ackermann Function

To state a tight bound for a sequence of DSU operations with both union by rank and path compression, theoretical analysis uses the **Ackermann function**. There are multiple ways to define the two-parameter Ackermann function; we use the following recursive variant:

\[
A(0,j)=j+1
\]

\[
A(i,0)=A(i-1,1),\quad i\ge1
\]

\[
A(i,j)=A(i-1,A(i,j-1)),\quad i,j\ge1.
\]

Higher levels i iterate the growth of lower levels. Increasing i even slightly causes A to grow extraordinarily fast.

A few initial values:

| i | A(i, i) |
| ---: | ---: |
| 1 | 3 |
| 2 | 7 |
| 3 | 61 |
| 4 | An astronomically large number |

Subsequent values far exceed numbers normally encountered in computing. This is why the inverse of the Ackermann function grows so slowly.

## 8. The Inverse Ackermann Function α(n)

With the variant A defined in the previous section, we define:

\[
\alpha(n)=\min\{i\ge1\mid A(i,i)\ge n\}.
\]

In other words, α(n) is the smallest index along the diagonal of the Ackermann table whose value reaches at least n. Because A grows extraordinarily quickly with i, only a small i is needed for A(i,i) to exceed huge n.

Under this convention:

- If n≤3, α(n)=1.
- If 3<n≤7, α(n)=2.
- If 7<n≤61, α(n)=3.
- For n larger than 61, α continues growing very slowly.

For example, under this exact convention, α(1,000)=4: A(3,3)=61 is not enough, while A(4,4) is already far larger than 1,000.

### Why Might Textbooks Give a Different Definition of α?

In the algorithms literature, there are multiple Ackermann variants and multiple inverse Ackermann conventions—such as using a row/column instead of the diagonal, or shifting indices by a few steps. Those definitions can yield different values for small n, yet all express the same ultra-slow growth rate and lead to the O(α(n)) DSU bound asymptotically.

When working on exercises or reading proofs, check which definition of α the source uses before comparing concrete values. The core result for DSU does not depend on this index-shift choice.

### How Small Is α(n)?

For all meaningful practical data sizes, α(n) remains a very small integer. Under common conventions, it is often said that α(n) does not exceed 4 or 5 in any deployable application. The exact number depends on the definition; what matters is that α(n) grows vastly slower than a logarithm.

Do not interpret O(α(n)) as "literally equal to 1" or ignore cost completely. It is an asymptotic bound for comparing algorithms; memory cost, cache behavior, branches, and representation choices can still affect real-world performance.

## 9. The Amortized Bound O(α(n))

Tarjan's classic result for DSU using union by rank (or size) with path compression states: with n elements and q find/union operations, the total time of the operation sequence is bounded by:

\[
O((n+q)\alpha(n)).
\]

Because each make-set takes O(1), some sources fold the n initializations into the operation count m and write O(m α(n)). Writing O((n+q) α(n)) makes explicit the n initial set creations and the q subsequent operations.

Hence, the average **amortized** cost per post-initialization operation is O(α(n)). This is a guarantee on total cost over the sequence of operations, not an expectation over random inputs.

### Complexity Table

| Operation/configuration | Guarantee |
| --- | --- |
| make-set(x) | O(1) |
| find(x) with union by rank, without path compression | O(log n) worst-case |
| find(x) with union by rank + path compression | O(α(n)) amortized |
| union(x, y) with both optimizations | O(α(n)) amortized (includes two finds) |
| n make-sets and q find/unions | O((n+q) α(n)) total time |
| Space | O(n) |

### Amortized Is Not Average-Case

- **Worst-case:** the maximum cost of an individual operation in the considered state.
- **Average-case:** the expected cost under a specified input/random distribution.
- **Amortized:** a bound on total cost over any valid sequence of operations; requires no random-input assumptions.

A single find may traverse O(log n) parent pointers if the current tree is tall. Afterward, path compression shortens paths so subsequent calls benefit. Amortized analysis accounts for both the initially higher cost and the payoff from path compressions.

## 10. Intuition Behind the Inverse Ackermann Bound Proof

Tarjan's full proof uses multi-level accounting and fast-growing Ackermann-style functions. We can understand the intuition without working through every inequality.

### Step 1: Rank Is Bounded by log n

Union by rank ensures the maximum rank does not exceed log₂ n. Meanwhile, a parent's rank is always strictly greater than its child's rank.

### Step 2: Path Compression Always Points to Higher Rank

When find compresses a path, a node is linked directly to the path's root. Since the root is an ancestor, it has a larger rank. Thus a node moves to a parent at a higher rank level.

### Step 3: Grouping Ranks into Growth Buckets

Instead of counting individual ranks, the proof groups ranks into buckets. Bucket boundaries are constructed using Ackermann values. When a parent pointer crosses buckets, path compression makes it jump into a higher bucket.

### Step 4: A Node Cannot Be Charged Many Times in the Same Bucket

One find may visit many nodes, but upon compression, those nodes are moved upward. Within the same rank bucket, a node can only be charged a limited number of times before its parent moves into a higher bucket. The number of buckets to consider is α(n).

As a result, the total number of parent-pointer traversals across the entire sequence is bounded by a quantity proportional to the number of operations times α(n), plus initialization:

\[
O((n+q)\alpha(n)).
\]

This is the **intuition of the proof**, not a replacement for the full proof. The key takeaway is that path compression reduces path lengths, while union by rank provides a monotonic rank ordering to bound how often a node can still be traversed.

## 11. DSU Example in Connected Components

Given an undirected graph with vertices 0 to 5 and edges:

\[
(0,1), (1,2), (3,4).
\]

Initially each vertex is a set. For each edge (u,v), call union(u,v):

~~~text
After union(0, 1):
{0,1}  {2}  {3}  {4}  {5}

After union(1, 2):
{0,1,2}  {3}  {4}  {5}

After union(3, 4):
{0,1,2}  {3,4}  {5}
~~~

Result:

- find(0) == find(2) is true.
- find(0) == find(4) is false.
- There are 3 connected components.

If edge (2,3) is processed next, components {0,1,2} and {3,4} are merged.

### Kruskal's Algorithm Application

Kruskal's algorithm sorts edges by increasing weight. For each edge (u,v):

1. If find(u) != find(v), this edge connects two different components; select the edge and call union.
2. If both representatives match, adding the edge forms a cycle; skip the edge.

DSU checks whether two vertices belong to the same component in O(α(n)) amortized cost. Total Kruskal time is typically dominated by the O(m log m) edge-sorting step, while DSU operations are nearly linear in the number of vertices/edges.

Classical DSU supports set merging and connectivity queries when **edges are only added**. It does not directly support deleting an arbitrary edge from the graph; dynamic connectivity with edge deletion requires different structures and algorithms.

## 12. Python Implementation: Union by Rank and Path Compression

The code below uses two-pass iterative path compression and union by rank. It also tracks component size at the root to illustrate the component_size query.

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.rank = [0] * n
        self.size = [1] * n
        self.components = n

    def find(self, x):
        if not 0 <= x < len(self.parent):
            raise IndexError("element outside DSU")

        # Pass 1: find the root.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Pass 2: compress all nodes on the path to the root.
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

        # Attach lower-rank tree to higher-rank tree.
        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]

        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1

        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        return self.size[self.find(x)]


dsu = DisjointSet(6)
for u, v in [(0, 1), (1, 2), (3, 4)]:
    dsu.union(u, v)

print(dsu.connected(0, 2))
# True
print(dsu.connected(0, 4))
# False
print(dsu.component_size(1))
# 3
print(dsu.components)
# 3

dsu.union(2, 3)
print(dsu.connected(0, 4))
# True
print(dsu.components)
# 2
~~~

### Reading the State Arrays

- parent[x]: parent pointer of x; roots point to themselves.
- rank[root]: rank used to choose the root during union; rank of non-root nodes is no longer used for merge decisions.
- size[root]: number of elements in the component at the root; read only after find.
- components: current number of sets; decremented by one when union actually joins two different roots.

`size` is maintained alongside to answer size queries; it does not replace `rank` in root-selection decisions in this snippet.

## 13. Path Compression Variants

Full path compression is the technique usually presented first, but it is not the only variant:

| Technique | Update behavior | Characteristics |
| --- | --- | --- |
| Full path compression | After finding root, every node on the path points straight to root | Flattens the entire traversed path |
| Path splitting | Each step sets current node's parent to grandparent and continues | Compresses progressively while climbing |
| Path halving | Each step skips a level, setting current parent to grandparent | Roughly halves path length |

These variants, when combined with union by rank/size in the standard way, also achieve the inverse Ackermann amortized bound. Implementation and proof details may differ; do not mix their loops without carefully checking the update invariants.

### Path Halving Illustration

~~~text
Before:

0
|
1
|
2
|
3
|
4

After find(4) performs path halving:
4 points up to 2, 2 points up to 0
~~~

Some parent pointers are shortened right while finding the root, even though not all nodes necessarily point straight to the root in a single call.

## 14. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Linking two arbitrary nodes instead of two roots | Can corrupt the forest or break set structure | Always call find before union |
| Skipping the equal-root check | Wrongly increments rank/decrements components | If both roots are equal, union returns false |
| Always attaching A to B | Can create O(n)-tall trees | Use union by rank or size |
| Treating rank as current height | Wrongly updates rank after path compression | Rank is a structural bound, not exact height |
| Incrementing rank on every union | Rank violates rule and breaks analysis | Only increment when two roots have equal rank |
| Path compressing without finding root first | Nodes may point to wrong representative | Find root first then compress, or use standard splitting/halving |
| Updating size on the child node after union | Component size is wrong | Add size only to the receiving root |
| Forgetting to update components | Component count is out of sync | Decrement by exactly one when union links two different roots |
| Claiming every find is O(1) worst-case | States the wrong bound | Clearly state O(α(n)) is amortized |
| Using DSU to delete arbitrary edges | Cannot split a merged set with basic union-find | Use an appropriate dynamic connectivity algorithm |

### Invariant Checklist

1. Every root points to itself.
2. Parent pointers form no cycles.
3. With union by rank, rank increases strictly along every parent edge.
4. find(x) always returns a root.
5. union decrements components only when the two roots differ.
6. Total size across roots equals n.
7. connected(a,b) is equivalent to the two elements sharing the same root.
8. Path compression does not change which component any element belongs to.

## 15. Self-Check Exercises

### Exercise 1 — Initial State

A DSU has 5 elements and no unions have been called. How many components are there? What does parent look like?

**Answer:** 5 components. With 0..4 numbering, parent = [0, 1, 2, 3, 4].

### Exercise 2 — Union by Rank

Two roots A and B both have rank 2. After union choosing A as the receiving root, what is A's rank?

**Answer:** A's rank increases to 3; B becomes a child of A.

### Exercise 3 — Different Ranks

Root A has rank 1, root B has rank 3. Which tree must union attach to which? Does rank change?

**Answer:** Attach A to B. B's rank stays 3 because the two ranks differ.

### Exercise 4 — Rank Bound

A root has rank 4. At least how many elements must it represent?

**Answer:** At least 2^4=16 elements.

### Exercise 5 — Height Bound

A DSU has n=64 elements and uses union by rank without path compression. What is the maximum height bounded by in edges?

**Answer:** floor(log₂ 64)=6 edges.

### Exercise 6 — Path Compression

The path from 7 to the root is 7 → 5 → 2 → 0. After full path compression, which nodes on the path have their parents updated?

**Answer:** Nodes 7, 5, and 2 all point directly to 0. Root 0 still points to itself.

### Exercise 7 — Unioning Elements in the Same Set

If find(a) == find(b), what should union(a,b) return and how does components change?

**Answer:** Returns false (no new merge); components stays unchanged.

### Exercise 8 — Computing α Under the Lesson's Definition

Under the convention A(1,1)=3, A(2,2)=7, A(3,3)=61, what is α(20)?

**Answer:** α(20)=3 because A(2,2)=7 has not reached 20, whereas A(3,3)=61 has.

### Exercise 9 — Amortized and Worst-Case

Can a single find take O(log n) while DSU still has O(α(n)) amortized cost per operation?

**Answer:** Yes. O(log n) describes the worst-case bound of an individual call under union by rank; O(α(n)) is the amortized bound over a sequence of operations thanks to path compression.

### Exercise 10 — Total Bound

There are n elements and q find/union operations. What is the standard total bound presented in this lesson?

**Answer:** O((n+q)α(n)), comprising n make-set calls and q find/union operations.

### Exercise 11 — Kruskal's Algorithm Application

In Kruskal's algorithm, if both endpoints of an edge have the same DSU representative, should that edge be added to the spanning tree being built?

**Answer:** No. Both vertices are already in the same component; adding the edge would create a cycle.

### Exercise 12 — Basic DSU Limitation

Can standard DSU support deleting an arbitrary edge and splitting a component into two components with a single find/union call?

**Answer:** No. DSU supports merging and representative queries; deleting arbitrary edges requires another dynamic connectivity structure.

---

**Key Takeaways:** Union by rank/size keeps tree height at O(log n); path compression shortens paths whenever finding representatives. Combining both techniques, a sequence of n initializations and q find/union operations takes total cost **O((n+q)α(n))**. α(n) is the inverse Ackermann function, growing extraordinarily slowly; this is an **amortized** bound, not O(1) worst-case per individual operation. Always link root to root, increment rank only when two ranks are equal, and ensure path compression does not alter which component an element belongs to.
