# Distinguishing Rank from Actual Height After Path Compression

In a **Disjoint Set Union (DSU, or Union-Find)** data structure, each element belongs to exactly one set. We need to quickly find the representative of the set containing an element and merge two sets when a new relation arrives. An efficient implementation uses parent-child trees combining **union by rank** and **path compression**.

The name `rank` easily causes confusion: it is often introduced as an estimate of tree height. Yet after path compression, parent links change and trees become shallower, while `rank` values **are never decremented or recomputed**. Thus rank is no longer the current height. It is metadata maintained by the merge rules and still serves as an **upper bound on the actual height of the rooted tree**.

This lesson belongs to the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on distinguishing **rank from actual height after path compression**, how rank is updated, the invariants it guarantees, and its complexity consequences.

## 1. Learning Objectives

After this lesson, you can:

1. Describe DSU using a `parent` array and explain the role of the representative/root.
2. Define the actual height of a DSU tree as the number of edges from the root to the deepest node.
3. Explain how rank is initialized and updated in union by rank.
4. Prove that a root's rank is an upper bound on the tree's actual height.
5. Explain why path compression reduces height without reducing rank.
6. Distinguish rank, height, depth, and size of a set.
7. Prove that a root with rank `r` represents a set of at least `2^r` elements.
8. Distinguish the `O(log n)` worst-case bound from the `O(α(n))` amortized bound when combining union by rank and path compression.
9. Read and implement `find` and `union` accurately without corrupting rank.
10. Recognize common mistakes when treating rank as if it were current height.

## 2. DSU Represents Sets as Parent-Child Trees

DSU supports two primary operations:

- `find(x)`: returns the representative of the set containing `x`.
- `union(a, b)`: merges the two sets containing `a` and `b`; if already in the same set, leaves the structure unchanged.

Each element is a node. The `parent` array stores each node's parent:

```text
parent[x] = x    if x is the root/representative
parent[x] = p    if p is the direct parent of x

Example:

       0
      / \
     1   2
        /
       3

parent[0] = 0
parent[1] = 0
parent[2] = 0
parent[3] = 2
```

Elements `0, 1, 2, 3` belong to the same set because following `parent` links from any of them leads to root `0`.

A root acts as its own parent. Some implementations use `-1` or `None` to represent a root; this lesson uses the `parent[root] == root` convention so pseudocode and examples remain consistent.

## 3. Distinguishing depth, height, rank, and size

The four quantities have distinct meanings:

| Quantity | Meaning | Changes after path compression? |
|---|---|---|
| **Depth of node `x`** | Number of edges from root to `x` | Can decrease |
| **Height of tree** | Maximum depth in the tree, i.e., longest root–leaf path in edges | Can decrease |
| **Rank of root** | Metadata maintained by union by rank, serving as an upper bound on height | Never decreases |
| **Size of set** | Number of elements in the component | Unchanged by path compression alone |

Example:

```text
       root
        |
        a
        |
        b
        |
        x

depth(x) = 3
height(tree) is at least 3
```

After `find(x)` compresses the path:

```text
       root
      / | \
     a  b  x

depth(x) = 1
height(tree) may drop to 1
```

`rank` is neither the depth of a specific node nor the element count. It is historical merge information, updated very infrequently.

## 4. How Does Union by Rank Work?

When merging two sets, we first find the two roots:

```text
ra = find(a)
rb = find(b)
```

If `ra == rb`, both elements already belong to the same set; nothing needs to be done.

If they differ, **union by rank** attaches the root with smaller rank as a child of the root with larger rank:

- If `rank[ra] < rank[rb]`, set `parent[ra] = rb`.
- If `rank[ra] > rank[rb]`, set `parent[rb] = ra`.
- If ranks are equal, choose one root as parent and increment that root's rank by one.

```text
UNION(a, b):
    ra = FIND(a)
    rb = FIND(b)

    if ra == rb:
        return false

    if rank[ra] < rank[rb]:
        parent[ra] = rb
    else if rank[ra] > rank[rb]:
        parent[rb] = ra
    else:
        parent[rb] = ra
        rank[ra] = rank[ra] + 1

    return true
```

Important point: compare only the ranks of **the two current roots**. Ranks of non-root nodes are not used to decide the new root of a union.

## 5. How Is Rank Initialized?

Initially, each element is a singleton set with one node:

```text
parent[i] = i
rank[i] = 0
```

A single-node tree has height `0` edges, so an initial rank of `0` is natural.

When two roots of the same rank `r` are merged:

1. One root becomes a direct child of the other root.
2. Maximum height can increase by one.
3. The new root's rank increases from `r` to `r+1`.

If two roots have different ranks, the lower-rank root is attached under the higher-rank root. The higher-rank root's rank **stays unchanged**.

Thus rank increases only when two roots have equal rank. Rank does not increase on every union, and does not decrease under any standard operation.

## 6. Rank Is an Upper Bound on Height, Not Actual Height

For DSU using union by rank and path compression, the key invariant is:

\[
\boxed{\operatorname{height}(T_r)\le \operatorname{rank}(r)}
\]

where `r` is the root of tree `T_r`. Height is measured as the number of edges on the longest path from the root to a node in the tree.

### Proof by Induction on Union Operations

**Base case:** An initial set has one node. Height is `0` and rank is `0`, so the inequality holds.

**Inductive step:** Suppose two trees have root ranks `r_1`, `r_2`, and each tree's height does not exceed its root's rank.

- If `r_1 < r_2`, the first tree is attached under the second root. The new height does not exceed `max(r_2, r_1+1)`. Since rank is an integer and `r_1 < r_2`, we have `r_1+1 ≤ r_2`; the new height does not exceed `r_2`. The new root's rank remains `r_2`.
- If `r_1 > r_2`, the argument is symmetric.
- If `r_1 = r_2 = r`, one root is attached under the other. The new height does not exceed `r+1`, and the new root's rank is incremented to `r+1`.

Hence the invariant continues to hold after union. Path compression only replaces a node's parent with an ancestor closer to the root; it cannot lengthen any path. Therefore the inequality continues to hold after find.

**Conclusion:** A root's rank is always an upper bound on current height, though it can be strictly greater than actual height.

## 7. What Does Path Compression Change?

`find(x)` follows parent links to the root. With **full path compression**, once the root is found, every node on the path is linked directly to the root:

```text
FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]
```

Example before calling `find(7)`:

```text
       0
       |
       2
       |
       4
       |
       7
```

After `find(7)`:

```text
       0
     / | \
    2  4  7
```

Nodes along the path are connected directly to root `0`. This makes subsequent `find` calls on those nodes faster.

Path compression modifies **parent pointers and actual depths**. It does not alter set membership, the representative root, rank, or size.

## 8. Why Not Decrement Rank After Path Compression?

Rank is used to decide how to attach two roots in future unions. It is designed as a **historical upper bound**, not a measurement that must always match current tree shape.

Suppose a root has rank `3`, and the tree once had height `3`. After several finds, all nodes may point directly to the root and actual height drops to `1`.

We still keep:

```text
rank[root] = 3
actual_height(root_tree) = 1
```

We do not decrement rank because:

1. The invariant `height ≤ rank` still holds.
2. Root rank still allows proving component-size and height bounds.
3. If rank were lowered based on current height, every compression might require recomputing the entire tree's height, destroying DSU's efficiency.
4. Unions only need to compare root ranks; they do not need exact height.

In other words, **path compression improves tree shape without rewriting rank history**.

## 9. Concrete Example: Rank 3 Yet Actual Height 1

Consider eight elements `0..7`, initially each a singleton set with rank `0`. Perform these unions in order:

```text
UNION(0, 1)
UNION(2, 3)
UNION(0, 2)
UNION(4, 5)
UNION(6, 7)
UNION(4, 6)
UNION(0, 4)
```

Each merge of two equal-rank roots increments the root's rank by one. Final structure before full compression:

```text
                 0 (rank 3)
               /   |    \
              1    2     4
                   |    / \
                   3   5   6
                           |
                           7

Longest path: 0 → 4 → 6 → 7
Actual height = 3
Rank of root 0 = 3
```

Next, call `find` on each element. Full path compression brings every element straight to the root:

```text
                 0 (rank 3)
             / / / | \ \ \
            1 2 3  4 5 6 7

Actual height = 1
Rank of root 0 still = 3
```

This example directly shows:

| Quantity | Before full compression | After full compression |
|---|---:|---:|
| Number of elements | 8 | 8 |
| Rank of root | 3 | 3 |
| Actual height | 3 | 1 |
| Number of components | 1 | 1 |

Rank is not a measurement of the tree's shape at the present moment.

## 10. Rank Is Not Component Size

Both rank and size are stored as metadata in certain implementations, yet their meanings differ:

- `size[root]` is the exact number of elements in the component.
- `rank[root]` is a height-related bound that increments according to the union by rank rule.

A rank-`3` root has at least `2^3 = 8` elements. However, the component can be much larger—such as 100 or 1,000 elements—while rank remains `3` if merges never bring two equal-rank roots together to increment rank.

If using **union by size**, we attach the smaller-size tree under the larger-size tree and update the new root's size. That is a different heuristic. Do not take size-update formulas and apply them to rank, or vice versa.

## 11. Why Must a Component of Rank r Have at Least 2^r Elements?

An important invariant of union by rank:

\[
\boxed{\operatorname{size}(T_r)\ge 2^r}
\]

where `r` is the root's rank.

### Proof by Induction

**Base case:** Initially each component has one element and rank `0`. We have:

\[
1=2^0.
\]

**Inductive step:** A root's rank increases from `r` to `r+1` only when merging two roots both of rank `r`.

By the induction hypothesis, each component before the merge has at least `2^r` elements. Since the two components are disjoint, the new component has at least:

\[
2^r+2^r=2^{r+1}
\]

elements. When unioning two roots of different ranks, the new root's rank does not increase and size only increases or stays the same, so the inequality still holds.

Path compression neither adds nor removes elements, so it never changes component size or violates this invariant.

From `2^r ≤ n`, it follows that:

\[
\boxed{r\le \lfloor\log_2 n\rfloor.}
\]

Combining with `height ≤ rank`, we obtain:

\[
\boxed{\operatorname{height}(T)\le \lfloor\log_2 n\rfloor.}
\]

This is why union by rank alone is enough to guarantee `O(log n)` height.

## 12. What Does Rank on a Non-Root Node Mean?

After a root is attached under another root, the rank field of the node that just lost root status usually keeps its old value. It is not decremented or updated to reflect its new depth.

Example:

```text
Before:
    A(rank 2)       B(rank 2)

Union:
    B becomes a child of A
    rank[A] = 3
    rank[B] = 2 (unchanged)

       A(3)
       |
       B(2)
```

Later `find(B)` returns `A`. If path compression links `B` directly to `A`, `B`'s rank remains `2`.

When executing `union(x, y)`, the algorithm calls find to obtain the roots first, then reads only `rank[root]`. A non-root node's rank is stale data, not the height of its current subtree, and must not be used as the representative rank for the whole component.

A secondary invariant of union by rank is that rank strictly increases going from child node to parent:

\[
\operatorname{rank}(x)<\operatorname{rank}(\operatorname{parent}(x))
\]

for every non-root node. Path compression links a node directly to an ancestor with an even larger rank, so this invariant is preserved.

## 13. Full Path Compression, Path Splitting, and Path Halving

There are several ways to compress paths:

| Variant | Update behavior | Characteristics |
|---|---|---|
| Full path compression | Every node on the path points straight to root | Aggressive compression on every find |
| Path splitting | Each node on the path points to its grandparent while traversing | Updates gradually along the path |
| Path halving | Typically updates every second node to point to grandparent | Fewer parent writes in some implementations |

Full path compression example:

```text
Before: r → a → b → c → x
After:  r → a
        r → b
        r → c
        r → x
```

Path splitting and path halving do not necessarily make every node a direct child of the root after a single find. However, when combined with union by rank, they also achieve nearly equivalent amortized bounds in standard analysis.

Common rule to preserve: these techniques only modify parent pointers to move closer to the root; they never decrease rank.

## 14. Python DSU Implementation

The example below uses union by rank and full path compression:

```python
class DisjointSetUnion:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x):
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, a, b):
        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        if self.rank[ra] < self.rank[rb]:
            self.parent[ra] = rb
        elif self.rank[ra] > self.rank[rb]:
            self.parent[rb] = ra
        else:
            self.parent[rb] = ra
            self.rank[ra] += 1

        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_count(self):
        return self.components
```

### Key Points in the Code

- `find` only modifies `parent`; it does not modify `rank`.
- `union` must call `find` first to get current representatives.
- Only when both roots have equal rank does the rank of the chosen parent root increment.
- If two elements already share a root, `union` returns `False` and does not decrement the component count.
- `components` decreases by exactly one when two distinct components are merged.

For integer indices `0..n-1`, the code above performs no index bounds checking. A production API should validate inputs or clearly specify the index range.

## 15. Example Verifying Rank Does Not Decrease on find

```python
dsu = DisjointSetUnion(8)

for a, b in [
    (0, 1),
    (2, 3),
    (0, 2),
    (4, 5),
    (6, 7),
    (4, 6),
    (0, 4),
]:
    dsu.union(a, b)

root = dsu.find(0)
rank_before = dsu.rank[root]

# Compress paths for all elements.
for x in range(8):
    dsu.find(x)

rank_after = dsu.rank[dsu.find(0)]

assert rank_before == 3
assert rank_after == 3
assert all(dsu.find(x) == root for x in range(8))
```

After the loop, every element points directly to the root. The root's rank remains `3`, because `find` does not update rank.

To measure actual height for illustration or debugging, you can walk parent chains from each element and take the maximum depth. Doing so costs at least `O(n)` across a component if checking every node; it should not be done inside every `find` in a high-performance implementation.

## 16. Complexity When Using Union by Rank Alone

Without path compression, union by rank still guarantees:

\[
\operatorname{height}(T)\le \lfloor\log_2 n\rfloor.
\]

Since `find` walks the tree's height:

- `find`: `O(log n)` worst-case.
- `union`: two finds plus a couple of assignments, hence `O(log n)` worst-case.
- Initializing `n` singletons: `O(n)`.

Rank prevents a tree from becoming an `n`-node chain during merges. Still, without path compression, repeated finds on deep nodes must keep traversing many parent pointers.

## 17. Complexity When Combining Union by Rank and Path Compression

When using both union by rank and path compression (or standard splitting/halving variants), an operation sequence has amortized bound:

\[
\boxed{O(\alpha(n))\text{ per DSU operation}}
\]

in common notation, where `α(n)` is the **inverse Ackermann function**. More precisely, for `m` operations on `n` elements, total time is typically bounded by:

\[
O((n+m)\alpha(n)).
\]

The function `α(n)` grows extraordinarily slowly; for all practical data sizes, it is just a very small number.

However, three statements must be distinguished:

1. **Worst-case of a single isolated find:** can still be `O(log n)` because before compression a tree has height at most rank, and rank is at most `log₂ n`.
2. **Amortized over a sequence of operations:** thanks to path compression and union by rank, average amortized cost is `O(α(n))`.
3. **Rank:** is not a direct time bound for every single operation; it bounds height and forms part of the proof.

Never write that every `find` is guaranteed to run in `O(1)` worst-case. The inverse-Ackermann bound is an amortized bound over a sequence of operations.

## 18. Why Can't Rank Be Reported as Height?

Suppose a system logs:

```text
component = {0, 1, 2, 3, 4, 5, 6, 7}
rank[root] = 3
actual_height = 1
```

If it reports `height = rank[root]`, the system reports `3` while current height is only `1`. This does not make union by rank wrong, but it misreports metrics if the goal is to:

- Estimate how many parent pointers the next find will traverse.
- Draw the current tree shape.
- Measure the actual effect of path compression.
- Profile or debug a running structure.

If actual current height is genuinely needed, measure it from current parent links. If only deciding which root becomes parent in union, using rank as metadata is right.

## 19. Rank and Height in Specific Scenarios

| Scenario | Root rank | Actual height | Reason |
|---|---:|---:|---|
| New singleton | 0 | 0 | One node, no edges |
| Merge two singletons | 1 | 1 | Two roots of equal rank |
| Merge two rank-1 trees | 2 | Possibly 2 | Lower tree attached under new root |
| Find compresses a deep path | Unchanged | Non-increasing, often drops | Parents linked closer to root |
| Find compresses entire component | Unchanged | Can drop to 1 | All non-root nodes point straight to root |
| Union with lower-rank root | Higher root's rank unchanged | Does not exceed root's rank | Shorter tree attached under taller tree |

Note: after path compression, height does not necessarily drop on every single find. If find visits a node that is already a direct child of the root, the shape may not change. Yet path compression never increases height.

## 20. Common Mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Decrementing `rank[root]` after each find | Rank is not current height | Keep rank; only path-compress parent |
| Incrementing rank on every union | Only unioning two equal-rank roots increases rank | Compare the two roots' ranks before attaching |
| Comparing ranks of `a`, `b` before find | `a`, `b` may not be roots | Call find first, then compare `rank[ra]`, `rank[rb]` |
| Using rank as size | Rank is not element count | If exact size is needed, store `size[root]` |
| Assuming rank always equals height | Path compression lowers height while rank stays unchanged | Treat rank as upper bound / historical metadata |
| Updating rank of every node on compressed path | Unnecessary and breaks rank semantics | Find only updates parent |
| Using rank of a non-root node | That rank is stale, does not represent the component | Use only the representative's rank |
| Forgetting the equal-roots case | Can wrongly increment rank or create cycles | Return immediately if `ra == rb` |
| Confusing node-count height with edge-count height | Off-by-one discrepancy in formulas | State convention; this lesson counts edges |
| Saying one find is always `O(α(n))` worst-case | Confuses amortized with worst-case | Distinguish single-call cost from sequence cost |
| Using `rank` as a node's depth | Rank does not track each node's position | Walk parent chain if depth is needed |

## 21. Practice Exercises

**Exercise 1 — Definitions.** How do rank and height differ after path compression?

**Hint:** Height measures current parent structure and can decrease; rank is non-decreasing metadata acting as an upper bound on height.

**Exercise 2 — Union.** Two roots have ranks `2` and `4`. Which root attaches under which? How does the new rank change?

**Hint:** The rank-`2` root becomes a child of the rank-`4` root; the rank-`4` root's rank stays unchanged.

**Exercise 3 — Equal Ranks.** Two roots both of rank `3` are merged. What is the new root's rank?

**Hint:** `4`, because rank increments by one only when two roots have equal rank.

**Exercise 4 — Path Compression.** A rank-`3` root has height `3`. After compressing all paths, height drops to `1`. Must rank change?

**Hint:** No. Rank remains `3`; the invariant `height ≤ rank` still holds.

**Exercise 5 — Size Bound.** A root has rank `5`. At least how many elements does its component have?

**Hint:** `2^5 = 32`.

**Exercise 6 — Rank Bound.** A component has `64` elements. What is the maximum possible rank of its root?

**Hint:** `floor(log₂ 64)=6`.

**Exercise 7 — Rank Is Not Size.** A component has 1,000 elements yet its root has rank `3`; is this a contradiction?

**Hint:** No. Rank only guarantees a lower bound of `2^3=8` elements, not equality with size.

**Exercise 8 — Non-Root Node.** A rank-`2` node is attached under a rank-`3` root, and later path compression links it directly to the root. Does that node's rank change?

**Hint:** No. Its old rank stays unchanged, and only the root's rank is used in union.

**Exercise 9 — Worst-Case.** When using only union by rank, what is the maximum cost of `find` in terms of `n`?

**Hint:** `O(log n)` because height does not exceed `floor(log₂ n)`.

**Exercise 10 — Amortized.** When using union by rank and path compression, how is the amortized bound usually written?

**Hint:** `O(α(n))` per operation over a sequence; total is usually written `O((n+m)α(n))`.

**Exercise 11 — Implementation.** In recursive `find`, which line performs full path compression?

**Hint:** `parent[x] = find(parent[x])`.

**Exercise 12 — Choosing Metadata.** An application needs the exact number of elements in a component. Should it use rank or size?

**Hint:** Use `size[root]`; rank is not the element count.

## 22. Checklist When Reading or Implementing DSU

Before concluding what rank means, verify:

1. **Root convention:** `parent[root] == root` or a different sentinel?
2. **Rank initialization:** do singletons start at rank `0` under the edge-count height convention?
3. **Union:** did it call find to obtain roots before comparing ranks?
4. **Equal ranks:** does it increment rank only when both roots have equal rank?
5. **Unequal ranks:** is the lower-rank root attached under the higher-rank root?
6. **Path compression:** does find only modify parent pointers, never lowering rank?
7. **Root rank:** is it understood as an upper bound on height rather than actual height?
8. **Non-root rank:** do you avoid using stale rank of a non-root node to decide union?
9. **Size:** if exact cardinality is needed, is size stored separately?
10. **Height:** if current height is needed, is it measured from parent pointers rather than reading rank?
11. **Complexity:** do you distinguish `O(log n)` worst-case from `O(α(n))` amortized?
12. **Component count:** does union decrement the component count only when two roots differ?

## 23. Summary

In DSU with union by rank, **rank is metadata built from merge history**, not the actual tree height at every point in time. Rank increments only when merging two roots of equal rank; when ranks differ, the lower-rank root is attached under the higher-rank root and the new root's rank stays unchanged.

Path compression alters parent pointers to bring nodes along the search path closer to the root. It can dramatically reduce actual height, yet **never reduces rank**. The key invariants remain:

\[
\operatorname{height}(T_r)\le\operatorname{rank}(r)
\quad\text{and}\quad
\operatorname{size}(T_r)\ge 2^{\operatorname{rank}(r)}.
\]

Therefore rank never exceeds `log₂ n`, union by rank alone guarantees `O(log n)` height, and when combined with path compression, operation sequences achieve the inverse-Ackermann amortized bound `O(α(n))`. When reading code or analyzing performance, use **rank to choose roots in union**, use **parent pointers to determine current structure**, and use **size separately** if you need exact element counts.
