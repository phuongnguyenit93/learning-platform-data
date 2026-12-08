# Union by Size or by Rank

**Disjoint Set Union (DSU)**, also called *Union-Find*, maintains a partition of elements into non-overlapping groups. The two core operations are `find(x)` to find the representative of the group containing x and `union(x, y)` to merge two groups.

DSU is typically represented as a forest of trees: each element points to its parent; the root of each tree is the representative of a set. If we always attach the root of one tree to the root of another arbitrarily, a tree can become a long chain and `find` must traverse many nodes. Two common heuristics prevent that: **union by size** and **union by rank**. Both choose the attachment direction based on information at the two roots to keep trees shallow.

When combining either heuristic with **path compression**, a sequence of DSU operations has nearly constant amortized cost, commonly described using the inverse Ackermann function \(\alpha(n)\). This lesson explains both root-selection strategies, proves why they bound height, provides Python implementations, and clarifies a common point of confusion: **rank is no longer the actual height of the tree after path compression**.

This lesson belongs to the **Disjoint Sets** chapter of the data structures course. We focus on parent forest invariants, rules for merging two roots, updating size/rank, correctness, and complexity.

## Learning Objectives

After this lesson, you can:

- Describe DSU as a forest of trees and explain the role of set representatives.
- State the union by size and union by rank rules.
- Prove why maximum height is O(log n) when using either heuristic alone.
- Explain that rank is a historical bound related to the number of elements, not the current height after path compression.
- Combine a union heuristic with path compression to achieve O(α(n)) amortized cost.
- Implement both DSU variants using `parent`, `size`, or `rank` arrays.
- Identify bugs such as updating metadata at a node that is no longer a root, incrementing rank incorrectly, or linking two elements directly instead of two roots.
- Choose union by size or rank based on implementation requirements and how DSU is used.

## 1. How Does DSU Store Sets?

Suppose we have elements `0, 1, ..., n-1`. Initially, each element lies in its own set:

\[
\{0\},\{1\},\ldots,\{n-1\}.
\]

Each set is represented by a tree. The `parent[x]` array stores the parent of x:

- If `parent[x] == x`, x is the root and also the set's representative.
- Otherwise, we follow parent pointers until reaching the root.
- Elements sharing the same root belong to the same set.

Example:

~~~text
Disjoint sets:

      0              3             6
     / \             |
    1   2             4
                     /
                    5

Representatives: 0, 3, 6
~~~

A corresponding parent array representation:

| Element x | parent[x] | Meaning |
|---:|---:|---|
| 0 | 0 | Root of the first set |
| 1 | 0 | Parent is 0 |
| 2 | 0 | Parent is 0 |
| 3 | 3 | Root of the second set |
| 4 | 3 | Parent is 3 |
| 5 | 4 | Parent is 4 |
| 6 | 6 | Root of the third set |

`find(5)` follows the path `5 -> 4 -> 3` and returns 3. `find(2)` returns 0. Because the two results differ, 5 and 2 are currently in different sets.

### Two Core Operations

- `find(x)`: returns the representative (root) of the set containing x.
- `union(x, y)`: if x and y are in different sets, merges the two sets; if already in the same set, leaves the partition unchanged.

A connectivity check helper is often written as:

~~~python
def connected(x, y):
    return find(x) == find(y)
~~~

DSU does not store an ordered list of members and does not return a path between two elements. It only supports querying whether two elements belong to the same component and merging components.

## 2. Why Can Arbitrary Attachment Be Slow?

Suppose on every merge we always make the first set's root the parent of the second set's root, without considering size or height:

~~~text
After many merges:

0
 \
  1
   \
    2
     \
      3
       \
        4
         \
          5
~~~

If the structure forms a chain of n nodes, `find` on the last node must traverse O(n) parent links. When there are many queries, this cost can be large.

Key point: DSU does not need to keep trees balanced in the sense of search trees. It only needs to maintain a parent forest so nodes in the same set share a root. However, how a root's parent is chosen directly affects height and `find` time.

**Union by size** and **union by rank** both attach the "smaller" root under the "larger" root. As a result, an element cannot be pushed down too many levels.

## 3. Union by Size

For each root r, store:

\[
size[r]=\text{number of elements in the set rooted at r}.
\]

When merging two sets with roots `rx` and `ry`:

1. If `rx == ry`, the two elements are already in the same set; return `False`.
2. Compare `size[rx]` and `size[ry]`.
3. Attach the root of the smaller set as a child of the root of the larger set.
4. Add the smaller set's size to the new root.
5. Update `size` only at the new root.

For example, merging a 3-element set with a 4-element set:

~~~text
Before:

   rx                 ry
  /  \             /  |  \
 a    b           c   d   e
 size=3           size=4

Attach the smaller tree to the larger tree:

          ry
       /  |  \
      c   d   e
     / \
    rx  ...
   / \
  a   b

size[ry] = size[rx] + size[ry]
~~~

The illustration only indicates the attachment direction; the actual rule is that the tree with fewer elements is attached to the root of the tree with more elements.

### Why Update Size at the Root?

In DSU, after `rx` becomes a child of `ry`, `rx` is no longer the set representative. The value `size[rx]` may remain stored, but it is no longer reliable metadata for querying the current set size. The valid size is stored at `size[ry]`.

If you later call `find(x)` and get `ry`, and want to know the size of the set containing x, read `size[ry]`, not `size[x]` or `size[rx]` arbitrarily.

## 4. Proof of O(log n) Height for Union by Size

Consider an element x. Whenever the tree containing x is attached to another tree, the union by size rule guarantees the new tree has size at least twice the old tree:

\[
size_{\text{new}}\ge 2\cdot size_{\text{old}}.
\]

Initially, a singleton set has size 1. After x is pushed down one level, the size of the set containing x is at least 2; after the next time, at least 4; then 8, 16, ...

After k depth increases:

\[
2^k\le n.
\]

Which implies:

\[
k\le \lfloor\log_2 n\rfloor.
\]

Because an element's depth only increases when the root of the tree containing it is attached to a larger tree, the height of a DSU tree is bounded by O(log n).

This is the height bound **even without path compression**. Path compression will make subsequent `find` paths even shorter.

### Rule When Two Sizes Are Equal

If `size[rx] == size[ry]`, either root can be chosen as the parent under a consistent rule, such as keeping `rx` as the root. Then:

\[
size[rx]\leftarrow size[rx]+size[ry].
\]

There is no need to order by ID or element value; what must be preserved is that when sizes differ, the root of the smaller tree is attached to the root of the larger tree.

## 5. Union by Rank

Union by rank does not store the number of elements in a set. Instead, each root has a `rank` field representing a **structural bound** used to decide which tree should be the parent.

Initialization:

\[
rank[x]=0
\]

because each element starts as a single-node tree.

When merging two sets with roots `rx` and `ry`:

1. If `rx == ry`, do nothing.
2. If `rank[rx] < rank[ry]`, attach `rx` under `ry`.
3. If `rank[rx] > rank[ry]`, attach `ry` under `rx`.
4. If both ranks are equal, choose one root as the parent and increment that root's rank by 1.

Pseudocode:

~~~python
def union_by_rank(x, y):
    rx = find(x)
    ry = find(y)

    if rx == ry:
        return False

    if rank[rx] < rank[ry]:
        parent[rx] = ry
    elif rank[rx] > rank[ry]:
        parent[ry] = rx
    else:
        parent[ry] = rx
        rank[rx] += 1

    return True
~~~

### Why Increment Rank Only When Both Ranks Are Equal?

If a rank-2 tree is attached under a rank-4 tree, the new tree's height/bound does not need to increase: the rank-4 tree is already tall enough to serve as parent.

If two trees of the same rank r are attached, the longest path in the new tree can increase by one level. Therefore the new root's rank increases from r to r+1.

Example:

~~~text
Merging two rank-1 trees:

      a                 b
     /                 /
    x                 y

Choose a as root:

          a
        /   \
       x     b
             |
             y

rank[a] increases from 1 to 2
~~~

The diagram only illustrates increasing the bound when two trees have equal rank; the exact structure also depends on earlier merges.

## 6. Rank Is Not Actual Height After Path Compression

This is the most easily misunderstood point about union by rank.

If only union by rank is used without path compression, a root's rank equals the tree's height under the convention that a leaf has height 0. When path compression is used, many nodes are linked directly to the root, reducing actual height. **Rank is not decreased accordingly**; it becomes a historical upper bound and no longer equals current height.

Example:

~~~text
Before find and compression:

      r
      |
      a
      |
      b
      |
      c

rank[r] may be 2 or larger depending on construction history.

After find(c) with path compression:

      r
    / | \
   a  b  c

Actual height decreases, rank[r] stays unchanged.
~~~

Therefore:

- Rank is metadata for union decisions.
- Rank is not the number of elements in the set.
- Rank does not necessarily equal current height.
- Do not update rank after every path compression.
- Only increment rank when merging two roots of equal rank.

### Why Is Rank Still Useful?

Even after the tree has been compressed, rank still retains historical information about the scale/structure required to build that root. The rank-based attachment rule still ensures trees are merged in a safe direction. There is no need to recompute actual height after each compression.

## 7. Proof That Rank Is Bounded by log n

A root can only reach rank r if two trees of rank r−1 were merged. Each tree of rank r−1 has at least \(2^{r-1}\) elements by induction. Hence the new tree has at least:

\[
2^{r-1}+2^{r-1}=2^r
\]

elements.

It follows for a set of at most n elements:

\[
2^r\le n
\quad\Longrightarrow\quad
r\le \lfloor\log_2 n\rfloor.
\]

Because union always attaches the lower-rank root under the higher-rank root, a path traverses strictly increasing rank levels when walking from a node to the root (before considering compression). Tree height is therefore bounded by O(log n).

Path compression only makes trees shorter; it does not violate this upper bound.

## 8. Path Compression Combined with a Union Heuristic

Union by size or rank keeps height at O(log n) even without path compression. However, a sequence of queries may repeatedly traverse the same parent paths. **Path compression** improves those paths:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

As `find(x)` walks from x to the root, it simultaneously sets the parent of visited nodes to the root. Subsequent `find` calls will traverse fewer links.

Example:

~~~text
Before find(5):

      0
      |
      1
      |
      2
      |
      3
      |
      4
      |
      5

After find(5) with path compression:

      0
   / /|\ \
  1 2 3 4 5
~~~

In practice, path halving or path splitting can be used to compress paths iteratively. These variants also combine well with union by size/rank.

### Amortized Cost

When combining path compression with union by size or union by rank, a sequence of m operations on n elements takes amortized time:

\[
O((n+m)\alpha(n)),
\]

where \(\alpha(n)\) is the inverse Ackermann function, which grows extraordinarily slowly. For all practical input sizes, this value is very small.

We must distinguish:

- **No path compression, with size/rank:** each `find` is O(log n) worst-case.
- **With path compression and size/rank:** the operation sequence has O(α(n)) amortized cost per DSU operation.
- **A single operation:** can still traverse O(log n) nodes under the height bound; O(α(n)) is an amortized bound over a sequence of operations, not a worst-case promise for individual calls.

## 9. Implementing DSU with Union by Size and Path Compression

The implementation below uses 0-based arrays:

- `parent[i] == i` means i is a root.
- `size[root]` is the number of elements in the set rooted at root.
- `find` compresses the entire path in two passes.
- `union` always attaches the smaller tree to the larger tree.

~~~python
class DSUBySize:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def find(self, x: int) -> int:
        if not 0 <= x < len(self.parent):
            raise IndexError("element out of range")

        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Compress every node on the path x -> root.
        while self.parent[x] != x:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node

        return root

    def union(self, x: int, y: int) -> bool:
        rx = self.find(x)
        ry = self.find(y)

        if rx == ry:
            return False

        if self.size[rx] < self.size[ry]:
            rx, ry = ry, rx

        # ry is the root of the smaller tree.
        self.parent[ry] = rx
        self.size[rx] += self.size[ry]
        self.components -= 1
        return True

    def connected(self, x: int, y: int) -> bool:
        return self.find(x) == self.find(y)

    def component_size(self, x: int) -> int:
        return self.size[self.find(x)]


dsu = DSUBySize(7)

assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(0, 2)
assert dsu.connected(1, 3)
assert not dsu.connected(1, 5)
assert dsu.component_size(3) == 4
assert dsu.components == 4
~~~

### Why Does `find` Use Two Passes?

The first pass finds the root. The second pass walks the same path again and points each node straight to the root. This approach is easy to follow and requires no recursion, so it does not depend on call stack limits.

An alternative is path halving:

~~~python
def find_with_path_halving(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
~~~

Path halving shortens the path right while climbing up. Regardless of compression method, the key invariant remains that every element ultimately points to the true root of its set.

## 10. Implementing DSU with Union by Rank and Path Compression

The rank variant keeps the same `parent` and `components`, replacing `size` with `rank`:

~~~python
class DSUByRank:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x: int) -> int:
        if not 0 <= x < len(self.parent):
            raise IndexError("element out of range")

        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])

        return self.parent[x]

    def union(self, x: int, y: int) -> bool:
        rx = self.find(x)
        ry = self.find(y)

        if rx == ry:
            return False

        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx

        self.parent[ry] = rx

        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1

        self.components -= 1
        return True

    def connected(self, x: int, y: int) -> bool:
        return self.find(x) == self.find(y)


dsu = DSUByRank(7)

assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(0, 2)
assert dsu.connected(1, 3)
assert not dsu.connected(1, 5)
assert dsu.components == 4
~~~

Here `rank` is read and updated only at roots. After `ry` is attached to `rx`, `rank[ry]` no longer participates in union decisions for the current component. Never increment rank at both roots, and never increment rank when one rank exceeds the other.

### Choosing Recursive or Iterative for find?

- Two iterative passes in `DSUBySize` avoid the call stack and show the compression process clearly.
- Recursion in `DSUByRank` is concise; with union by rank, pre-compression height is O(log n), so recursion depth is also logarithmically bounded.
- Either style of `find` can be used with either heuristic; union by size/rank and path compression are two independent choices.

## 11. Comparing Union by Size and Union by Rank

Both heuristics attach the "smaller" root under the "larger" root, but the information used to decide differs.

| Aspect | Union by size | Union by rank |
|---|---|---|
| Metadata | Number of elements in set at root | Rank at root |
| Initialization | `size[x] = 1` | `rank[x] = 0` |
| When rank/size differ | Smaller set root under larger set root | Lower-rank root under higher-rank root |
| When equal | Choose one root as parent; add size | Choose one root as parent; increment its rank by 1 |
| Metadata after union | Add size at new root | Increment rank only when ranks are equal |
| Meaning of metadata | Actual component size | Structural/historical bound, not current height after compression |
| Height without compression | O(log n) | O(log n) |
| With path compression | O(α(n)) amortized | O(α(n)) amortized |

### Which Approach Should You Choose?

- **Union by size** is intuitive when the application needs to know the number of elements in each component. Size at the root is also useful for statistical queries.
- **Union by rank** uses small metadata and a compact update rule. It suffices to bound height without storing element counts.
- In many applications, both have the same asymptotic performance when paired with path compression. Choose based on the information the application needs and implementation clarity.

There is no need to store both `size` and `rank` simultaneously unless there is a specific requirement. Storing both fields increases metadata and adds extra invariants to maintain.

## 12. Invariants to Maintain After Every Union

After every operation, DSU must satisfy:

1. **Valid parent:** every `parent[x]` is an index within the element range.
2. **Self-pointing root:** if x is a root then `parent[x] == x`.
3. **No parent cycles:** following parent must eventually reach a root.
4. **One root per component:** all elements in the same component share the same root.
5. **No unintended merges:** `union(x,y)` alters the structure only if the two roots differ.
6. **Valid metadata at roots:** `size[root]` is the actual member count; `rank[root]` obeys the rank rule.
7. **Component count:** decreases by exactly 1 on a successful union; unchanged if both elements were already in the same set.

Path compression only modifies parent pointers along the path to the root. It does not change set membership or component count.

### Checking Size Metadata

To verify `size` during debugging, you can count elements per root and compare against `size[root]`. This takes O(n) once root labels are computed for each element; it does not need to run inside every union in production.

Rank is harder to validate by comparing against current height after path compression because rank is not current height. You can check historical structural conditions or build a dedicated validator, but never conclude rank is wrong merely because the tree was compressed shallower.

## 13. Complexity

Let n be the number of elements and m be the number of `find`/`union` operations.

| Configuration | Find | Union | Notes |
|---|---:|---:|---|
| Arbitrary attachment, no compression | O(n) worst-case | O(n) due to find | Tree can form a chain |
| Union by size, no compression | O(log n) worst-case | O(log n) worst-case | Logarithmic height |
| Union by rank, no compression | O(log n) worst-case | O(log n) worst-case | Rank bounded by log n |
| Size + path compression | O(α(n)) amortized | O(α(n)) amortized | Over a sequence of operations |
| Rank + path compression | O(α(n)) amortized | O(α(n)) amortized | Over a sequence of operations |

Total time for n initialization operations and m DSU operations with a heuristic and path compression is:

\[
O((n+m)\alpha(n)).
\]

Space for parent plus size or rank is O(n).

### Why Not Say Every find Is O(1)?

The inverse Ackermann function grows so slowly that for practical data, amortized cost is nearly constant. However, that is an **amortized** analysis over a sequence of operations, not a claim that each individual call always executes a fixed constant number of steps.

If you need a simple per-operation bound without path compression, union by size/rank guarantees O(log n) worst-case.

## 14. Applications: Connected Components and Kruskal's Algorithm

DSU is useful when merging groups and checking whether two elements already belong to the same group.

### Connected Components

For an undirected graph, initially each vertex is a component. When reading edge `(u, v)`:

- If `find(u) != find(v)`, merge the two components.
- If equal, the two vertices are already connected via processed edges.

After processing all edges, two vertices are connected if and only if they have the same representative.

### Kruskal's Algorithm

Kruskal sorts edges by increasing weight. For each edge `(u, v)`:

1. If `find(u) == find(v)`, adding the edge would create a cycle; skip it.
2. If they differ, pick the edge and call `union(u, v)`.

DSU makes component checking/merging very fast. Total algorithm cost is typically dominated by edge sorting O(E log E), while DSU operations take nearly O(E α(V)).

### Limitations of DSU

DSU supports **merging** components, but does not support splitting a set into two sets in the standard model. If a graph deletes edges dynamically and needs connected components updated after deletions, standard DSU is not enough; more complex dynamic structures or an appropriate offline strategy are needed.

## 15. Common Mistakes

1. **Linking `x` directly under `y` instead of linking roots:** can corrupt structure and break the partition.
2. **Not calling find before union:** you must merge two representatives, not two arbitrary nodes.
3. **Adding size to the old root after swapping directions:** determine the new root first, then add metadata correctly.
4. **Reading `size[x]` when x is not a root:** reliable size only resides at the current root.
5. **Updating rank at both roots:** only the new root's rank changes, and only when the two ranks are equal.
6. **Incrementing rank when ranks differ:** wrong; attaching a lower-rank tree to a higher-rank tree does not increase the root's rank.
7. **Treating rank as actual height after path compression:** compression reduces height, but rank does not decrease.
8. **Decrementing rank after compression:** do not do this; rank is historical metadata for union.
9. **Forgetting to check `rx == ry`:** if in the same set, do not decrement components and do not add size/increment rank.
10. **Forgetting to decrement component count:** decrement only when union actually connects two different roots.
11. **Thinking union by size/rank alone gives O(1):** its worst-case bound is O(log n); near-constant amortized cost requires path compression.
12. **Calling O(α(n)) the worst-case for each find:** it is an amortized bound for a sequence of operations.
13. **Using path compression while omitting the union heuristic:** the standard O(α(n)) result of the heuristic pair does not automatically apply.
14. **Not validating input indices:** can read wrong entries or go out of array bounds.
15. **Assuming DSU supports split:** standard union-find only merges, never splits components.
16. **Storing size/rank on every node and reading them arbitrarily:** metadata on nodes that are no longer roots may be stale.

## 16. Self-Check Exercises

**Question 1.** A DSU has two components: A has 3 elements, B has 7 elements. Under union by size, which root becomes the parent? What is the new size?

**Question 2.** Why does union by size guarantee an element's depth can increase at most O(log n) times?

**Question 3.** Two roots have ranks 2 and 4. After union by rank, which root becomes the parent and what is the new rank?

**Question 4.** Two roots both of rank 3 are merged. What is the new root's rank? Why does rank increase only in the equal-rank case?

**Question 5.** A node has rank 5 after many path compressions, yet the tree's actual height is only 2. Is this a bug? Explain.

**Question 6.** Prove that a root of rank r represents a component with at least \(2^r\) elements.

**Question 7.** If `union(x, y)` calls find and gets the same root, do `components`, size, and rank change?

**Question 8.** Why should you not keep reading `size[ry]` as the current component size after attaching root `ry` under `rx`?

**Question 9.** Compare find complexity when using union by size alone versus combining union by size and path compression.

**Question 10.** Why can't we conclude every `find` call is O(1) just because DSU analysis gives O(α(n))?

**Question 11.** In Kruskal's algorithm, when is an edge `(u, v)` skipped based on the DSU result?

**Question 12.** Can standard DSU directly handle deleting an edge that splits a connected component into two? Why?

### Suggested Answers

1. The root of B (7 elements) becomes parent of A's root (3 elements); the new size is **10**.
2. Every time the tree containing an element is attached under another, the size of its component at least doubles. After k times, size is at least \(2^k\), not exceeding n; thus k ≤ log₂n.
3. The rank-4 root becomes parent; rank stays **4**.
4. New rank is **4**. Two equal-rank trees can increase the height/bound by one level when merged; when ranks differ, the higher-rank tree is already tall enough to be parent.
5. No. Rank is a historical bound for union; path compression lowers actual height without lowering rank.
6. Base case rank 0 has at least 1=\(2^0\) element. To reach r, two rank-(r−1) trees must merge; each has at least \(2^{r-1}\) elements, so the new tree has at least \(2^r\).
7. No. Both elements are already in the same set; no new root link is made, size/rank do not change, and components does not decrement.
8. `ry` is no longer a root; meaningful size metadata for the component is maintained only at the new root `rx`.
9. Union by size without compression: O(log n) worst-case per find. Combined with path compression: O(α(n)) amortized over an operation sequence.
10. α(n) is an amortized bound for a sequence of operations; a single find can still traverse O(log n) nodes under the height bound.
11. When `find(u) == find(v)`, both vertices are already in the same component; adding the edge would form a cycle so it is skipped.
12. No. Standard DSU supports merging but not splitting components on edge deletion; a different dynamic connectivity algorithm/structure is needed.

## Key Takeaways

Union by size attaches the root of the **smaller** component under the root of the larger component, then adds sizes at the new root. Every time an element's depth increases, the size of its set at least doubles; thus height is O(log n).

Union by rank attaches the lower-rank root under the higher-rank root. When two ranks are equal, choose one root as parent and increment only that root's rank by one. Rank is bounded by log₂n because a rank-r root requires at least \(2^r\) elements. **After path compression, rank is no longer actual height and must not be decremented with height.**

Combining either heuristic with path compression yields O(α(n)) amortized cost per operation over a DSU sequence; without compression, each find remains O(log n) worst-case. Size is useful when you need the component's element count; rank suffices to decide attachment direction without storing sizes. Both require merging two roots, updating metadata accurately at the new root, and doing nothing when two elements are already in the same set.
