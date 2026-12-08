# Persistent Segment Trees for Historical Queries

A **persistent segment tree** is a data structure that preserves multiple states of the same array across updates. Each version has its own tree root; when updating a version, we create new nodes along the path from the root to the modified leaf and reuse all unaffected nodes. As a result, old versions remain intact, while a new version requires only O(log n) additional nodes.

This structure is particularly useful for historical queries: "What was the range sum of `[l,r)` in the state after the 5th update?", "What was the value at index `i` before modification?", or "Which initial state do two history branches share?". Instead of copying the entire array for every version, a persistent segment tree shares most of its structure across versions.

The core idea is **immutability**: once a node is created, its contents are never modified. An update creates a path of new nodes, while unchanged branches continue pointing to old nodes. Each root is a complete logical snapshot of the array at a point in time.

This lesson belongs to the **Immutability and Versions** chapter of the data structures module. We will build a sum segment tree, apply path copying, manage version roots, query any version, analyze memory, and compare with full array copying, rollback, and other persistent structures.

## Learning Objectives

After this lesson, you will be able to:

- Explain persistence and distinguish partial from full persistence conceptually.
- Describe why segment trees are well suited to creating multiple versions via path copying.
- Explain immutable nodes, version roots, and structural sharing.
- Build an initial segment tree for an array.
- Create a new version when assigning an element at index `i`.
- Query range sums on any old or new version.
- Analyze new nodes per update and total memory.
- Distinguish updating on one history line from updating from any version.
- Recognize common bugs when accidentally mutating shared nodes.
- Compare persistent segment trees with full-array snapshots, rollback, and standard segment trees.

## 1. The State History Problem

Suppose an integer array is updated multiple times:

- Version 0: initial state.
- Version 1: modify index 2.
- Version 2: modify index 5 based on version 1.
- Version 3: go back to version 0 and modify index 1.

We want to keep the ability to query any version after creating subsequent versions.

If there is only one mutable array, updates overwrite old values. To retain history, the simple approach is to copy the whole array before each update. Yet if the array has `n` elements and there are `q` updates, that approach requires O(nq) memory for the copies.

A persistent segment tree leverages the hierarchical structure of a segment tree. A point update affects only one leaf and its ancestors; other branches stay untouched. We create copies only for the affected path.

### Small Example

Initial array:

\[
A_0=[2,4,6,8].
\]

Create version 1 by assigning `A[1]=10`:

\[
A_1=[2,10,6,8].
\]

Create version 2 from version 1 by assigning `A[3]=1`:

\[
A_2=[2,10,6,1].
\]

All three versions coexist. Querying the sum on range `[0,4)` returns 20, 26, and 19 respectively. Version 0 still returns 20 even though two updates have occurred.

## 2. Persistence and Immutability

A data structure is **persistent** when previous versions remain usable after updates create new versions.

We can distinguish:

- **Partial persistence:** every version can be read, but only the latest version can be updated.
- **Full persistence:** updates can start from any version, creating history branches.
- **Confluent persistence:** multiple versions can be combined into a new version; this is a stronger form and requires dedicated design.

A persistent segment tree using path copying naturally supports full persistence: an update takes any root and returns a new root. Old roots do not change.

### Node Immutability

For a sum segment tree, each node stores:

- The index range the node represents.
- The sum of elements in that range.
- Pointers to left and right child nodes.

An immutable node means that after creation:

- `sum` is never modified.
- `left` and `right` pointers are never changed.
- No update overwrites data of a node used by another version.

When a branch needs to change, we create new nodes with pointers to the appropriate child nodes. Old nodes remain alive to serve old roots.

## 3. Baseline Segment Tree

For an array `A` with `n` elements, the root segment tree manages the half-open index interval `[0,n)`.

- Leaves represent a single element `A[i]`.
- Internal nodes manage the union of their two child intervals.
- For the range sum problem, `sum(node) = sum(left) + sum(right)`.

Example `A=[2,4,6,8]`:

~~~text
                 [0,4) sum=20
                 /           \
         [0,2) sum=6       [2,4) sum=14
          /      \          /       \
      [0,1)    [1,2)    [2,3)     [3,4)
        2         4        6          8
~~~

The balanced tree has height O(log n). A standard range sum query visits O(log n) boundary nodes and fully covered nodes; time is O(log n) for a range query on the segment tree.

### Half-Open Interval Convention

This lesson uses the interval `[l,r)`: includes `l` and excludes `r`.

- The entire array is `[0,n)`.
- A single element at `i` is `[i,i+1)`.
- An empty range is when `l=r`.
- Valid condition is `0≤l≤r≤n`.

This convention allows splitting at `mid` without overlapping elements: `[lo,mid)` and `[mid,hi)`.

## 4. Path Copying: Copying the Update Path

Suppose we want to assign `A[i]=x`.

In a segment tree, only one path from the root to leaf `i` is affected:

1. Create a new node for the root.
2. Determine whether `i` belongs to the left half or right half.
3. Recursively update the corresponding child node and obtain a new pointer.
4. The other pointer continues pointing to the old node.
5. Recompute `sum` of the new node from its two children.
6. Return the new root.

Nodes not on the path are shared between old and new versions.

~~~text
Before update at index 1:

          R0
         /  \
       A      B
      / \    / \
     C   D  E   F

After update, only path R-A-D is newly created:

          R1
         /  \
       A'     B  <--- reused
      / \
     C  D'

R0 still points to A, B.
R1 uses A', B.
C, B, E, F are shared.
~~~

With a balanced tree, the root-to-leaf path has O(log n) nodes. Thus, each point update creates only O(log n) new nodes instead of copying all O(n) nodes.

### Structural Sharing

**Structural sharing** is when multiple versions jointly point to an immutable node. This is why memory decreases: unchanged nodes are shared, and changed nodes are replaced by new instances.

Sharing is safe only when nodes are truly immutable. If one version directly mutates shared node B, other versions are also altered.

## 5. Point Updates and Creating a New Root

Define the operation:

\[
update(root, lo, hi, i, x)\rightarrow root'.
\]

Conditions:

- `root` manages the range `[lo,hi)`.
- `i` belongs to that range.
- `x` is the new value to assign at `i`.

If `hi−lo=1`, this is a leaf; create a new leaf with `sum=x`.

If it is an internal node:

- `mid=(lo+hi)//2`.
- If `i<mid`, update the left child; keep the right child intact.
- Otherwise, update the right child; keep the left child intact.
- Create a new node with sum equal to the sum of the two new/old children.

Never modify old nodes. The result is a new root representing the entire array after the update.

### Value Assignment vs. Delta Addition

There are two common APIs:

- **Point assignment:** assign `A[i]=x`. This is the API used in this lesson.
- **Point addition:** `A[i]+=delta`. To use this approach, you must read the old value at `i` or pass the precomputed new value from the caller.

With assignment, the new leaf stores `x` directly. Ancestor nodes recompute sums. Both variants require only O(log n) new nodes.

## 6. Querying Any Version

Because each version has its own root, querying takes the root of the version to read:

\[
query(root,l,r)\rightarrow sum(A_{version}[l:r]).
\]

Recursive rules:

- If the node is empty or the node's range does not intersect `[l,r)`, return 0.
- If the node's range lies completely within `[l,r)`, return the node's `sum`.
- If it partially intersects, query both children and add the results.

Querying only reads nodes, creates no new nodes, and modifies no state.

### Historical Query Example

With:

- `A0=[2,4,6,8]`
- `A1=[2,10,6,8]`
- `A2=[2,10,6,1]`

We have:

| Version | Root | Query [0,4) | Query [1,3) |
|---|---|---:|---:|
| 0 | root0 | 20 | 10 |
| 1 | root1 | 26 | 16 |
| 2 | root2 | 19 | 16 |

The same `query` function operates on all three roots. No rollback to an old state is needed before querying.

## 7. Version Management and History Branching

We can store a list `roots`, where `roots[v]` is the root of version `v`.

- `roots[0]` is the initial tree.
- When updating the latest version, use `roots[-1]` as the source.
- When branching from history, pick any `roots[v]`.
- The returned root is appended to the list to create a new version.

Example:

~~~text
                 root0
                /     \
           update A   update B
              |          |
            root1      root2
              |
           update C
              |
            root3

root2 remains an independent branch from root0.
root3 is created from root1.
~~~

This is full persistence: a new version can be created from any old root. Version ordering is creation order, not necessarily a single linear chain.

### Version ID

An API can assign monotonically increasing version IDs:

- `update(version_id, i, value)` reads the source root.
- Creates a new root.
- Stores the new root at the next version ID.
- Returns the new ID.

Do not overwrite old `roots[version_id]`. Pruning history is a separate version-lifecycle operation and must ensure no client is still using that root.

## 8. Python Implementation of a Persistent Segment Tree

The example uses immutable nodes with `dataclass(frozen=True)` (Python 3.7 or higher). Each update creates new nodes along the path and reuses unchanged child nodes.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    total: int
    left: "Node | None" = None
    right: "Node | None" = None


class PersistentSegmentTree:
    def __init__(self, values):
        if not values:
            raise ValueError("values must not be empty")

        self.n = len(values)
        self.roots = [self._build(values, 0, self.n)]

    def _build(self, values, lo, hi):
        if hi - lo == 1:
            return Node(total=values[lo])

        mid = (lo + hi) // 2
        left = self._build(values, lo, mid)
        right = self._build(values, mid, hi)
        return Node(total=left.total + right.total, left=left, right=right)

    def update(self, version, index, value):
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or not 0 <= version < len(self.roots)
        ):
            raise IndexError("unknown version")
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or not 0 <= index < self.n
        ):
            raise IndexError("index out of range")

        new_root = self._update(
            self.roots[version], 0, self.n, index, value
        )
        self.roots.append(new_root)
        return len(self.roots) - 1

    def _update(self, node, lo, hi, index, value):
        if hi - lo == 1:
            return Node(total=value)

        mid = (lo + hi) // 2
        if index < mid:
            new_left = self._update(node.left, lo, mid, index, value)
            new_right = node.right
        else:
            new_left = node.left
            new_right = self._update(node.right, mid, hi, index, value)

        return Node(
            total=new_left.total + new_right.total,
            left=new_left,
            right=new_right,
        )

    def query(self, version, left, right):
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or not 0 <= version < len(self.roots)
        ):
            raise IndexError("unknown version")
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
            or not 0 <= left <= right <= self.n
        ):
            raise ValueError("invalid query range")
        if left == right:
            return 0

        return self._query(
            self.roots[version], 0, self.n, left, right
        )

    def _query(self, node, lo, hi, ql, qr):
        if node is None or qr <= lo or hi <= ql:
            return 0
        if ql <= lo and hi <= qr:
            return node.total

        mid = (lo + hi) // 2
        return (
            self._query(node.left, lo, mid, ql, qr)
            + self._query(node.right, mid, hi, ql, qr)
        )


tree = PersistentSegmentTree([2, 4, 6, 8])
v0 = 0

v1 = tree.update(v0, 1, 10)  # [2, 10, 6, 8]
v2 = tree.update(v1, 3, 1)   # [2, 10, 6, 1]
v3 = tree.update(v0, 0, 7)   # new branch from v0: [7, 4, 6, 8]

assert tree.query(v0, 0, 4) == 20
assert tree.query(v1, 0, 4) == 26
assert tree.query(v2, 0, 4) == 19
assert tree.query(v3, 0, 4) == 25

assert tree.query(v0, 1, 3) == 10
assert tree.query(v1, 1, 3) == 16
assert tree.query(v2, 1, 3) == 16
assert tree.query(v3, 1, 3) == 10

assert tree.query(v0, 2, 2) == 0
~~~

### Reading the Code via Invariants

- `Node` is frozen, so `total`, `left`, or `right` cannot be reassigned.
- `_build` creates the initial tree.
- `_update` creates new nodes on a single path only; unchanged children are reused.
- `roots` stores one root per version.
- `query` only reads the selected root.
- `update(version, ...)` can accept any version ID, so the example supports branching.

Python uses object references to share nodes. In languages with manual memory management, ensure old nodes stay alive as long as another root or node points to them.

## 9. Time Complexity

With `n` elements and a balanced tree:

| Operation | Time |
|---|---:|
| Initial build | O(n) |
| Range sum query | O(log n) |
| Point assignment creating new version | O(log n) |
| Fetch root by version ID | O(1) |
| Store a new root | O(1) |

A point update creates O(log n) new nodes because only a single root-to-leaf path is copied. A standard segment tree query visits O(log n) boundary/canonical nodes for a contiguous range.

If using other operations such as range updates with lazy propagation, node-copying costs and mechanics differ; every node whose lazy tag or pointers change must be cloned. Do not reuse the point-update code above as if it supports range updates.

## 10. Memory Complexity

The initial segment tree has O(n) nodes. Each point update creates O(log n) new nodes. With `q` new versions created by `q` updates:

With interval halving until each leaf holds one element, the initial tree has exactly `2n−1` nodes. Maximum depth is O(log n), so each update creates at most O(log n) nodes along one root-to-leaf path.

\[
Space=O(n+q\log n).
\]

If only `q` queries are performed without updates, no new nodes are created. If updating repeatedly from different roots, the total bound remains `O(n+q log n)` because each update adds at most O(log n) nodes.

### Comparison with Copying the Entire Array

| History storage method | Memory for q updates |
|---|---:|
| Copy array every time | O(nq) |
| Persistent segment tree | O(n+q log n) |
| Keep only latest state | O(n) |

When `q` and `n` are large, path copying can save substantially. However, each node has pointer and object overhead; for small arrays or few versions, array copies can be simpler and faster in practice.

## 11. Why Must Old Nodes Not Be Mutated?

Suppose `root0` and `root1` both point to node B. If updating `root1` directly modifies `B.total`, `root0` also observes the new value because both roots reference the same object.

That breaks snapshot semantics: `root0` no longer represents the old state.

Immutability requires:

- Shared nodes are read-only.
- Every change creates new nodes.
- New nodes can point to unchanged old nodes.
- The version root is the sole entry point defining state.

In Python code, `frozen=True` helps block attribute assignment after initialization. Yet immutability is a broader design rule: if a node holds a mutable list and code mutates that list, `frozen=True` does not make the list's contents immutable. Hence the example uses only immutable node references.

## 12. Variants and Extensions

### Persistent Segment Tree for Min/Max/GCD

The tree structure does not only store sums. It can store:

- Minimum or maximum of a range.
- GCD of a range.
- XOR of a range.
- Any associative combining operation.

The condition is that each node can compute its aggregate value from its two child nodes. Path copying then preserves the exact same principle.

### Persistent Frequency Tree

One variant stores key frequencies across value ranges. It is commonly used for statistical queries like k-th smallest or count of elements smaller than `x` in a prefix. Each version represents the frequency distribution at a point in time.

### Lazy Propagation

Persistent segment trees support range updates by copying visited nodes and keeping separate lazy tags per version. Care must be taken not to mutate tags or pointers on shared nodes. A range update typically creates O(log n) nodes in certain standard lazy structures, though details depend on update types and how tags are pushed; analyze separately rather than applying mechanically.

## 13. Comparison with Snapshots, Rollback, and Mutable Segment Trees

| Technique | Keeps old versions? | Branches from old version? | Memory idea |
|---|---|---|---|
| Mutable segment tree | No | No | O(n) for current state |
| Full array copy | Yes | Yes | O(n) per version |
| Rollback + change log | Within log and rollback order | Usually requires sequential coordination | O(recorded changes) |
| Persistent segment tree | Yes | Yes | O(n+q log n) for q point updates |

### Full-Array Snapshot

Easy to understand and implement. Every version is independent with no shared nodes to worry about. In return, O(n) elements are copied per update.

### Rollback

Rollback saves old values before mutating, then restores them in reverse order. This technique is useful in offline algorithms or DFS over state spaces. However, it typically maintains only one active mutable state alongside a log; random access to multiple concurrent versions requires careful checkpoint and operation-order management.

### Persistent Segment Tree

Retains multiple roots simultaneously, enabling direct historical queries and branching. In return, node lifetimes, roots, and shared memory must be managed.

## 14. Common Mistakes

1. **Mutating old nodes in place:** all versions sharing that node are altered.
2. **Copying both branches on every update:** loses structural sharing benefits and can blow up cost to O(n).
3. **Storing only the latest root:** leaves no way to query previous versions.
4. **Updating the wrong source root:** a history branch may start from an unintended version.
5. **Confusing assignment with addition:** `A[i]=x` differs from `A[i]+=delta`.
6. **Using closed intervals in one function and half-open in another:** causes off-by-one index bugs or over-counting elements.
7. **Not validating version IDs:** may query a non-existent root.
8. **Not validating `i` or `[l,r)`:** out-of-bounds access or wrong results.
9. **Not creating new nodes for ancestors:** sums in the new version are not fully updated.
10. **Using mutable payloads inside frozen nodes:** outer attributes are immutable while nested data can still change.
11. **Assuming queries create versions:** queries are read-only and need not add roots.
12. **Thinking memory is only O(log n):** each update creates O(log n) nodes, but total memory also includes the initial tree and all nodes from prior updates.
13. **Confusing version count with branch count:** multiple versions can originate from the same old root.
14. **Using a persistent segment tree when only current state is needed:** a mutable segment tree can be simpler and more economical.
15. **Applying path copying blindly with lazy propagation:** tags/nodes must be cloned before modification.

## 15. Self-Check Exercises

**Question 1.** What is the core difference between a persistent data structure and a mutable data structure?

**Question 2.** Why does a point update on a persistent segment tree only need to create O(log n) new nodes?

**Question 3.** With `A0=[2,4,6,8]`, create `A1` by assigning `A1[1]=10`. What are the `[0,4)` sums of `A0` and `A1` respectively?

**Question 4.** If `root0` and `root1` both point to node B, what happens if B is mutated in place?

**Question 5.** Why do immutable nodes enable safe structural sharing?

**Question 6.** In an API using `roots[v]`, how do you create a new branch from version 0 after version 2 already exists?

**Question 7.** With an initial tree of `n` leaves and `q` point updates, what is the total memory?

**Question 8.** Does `query [l,r)` create new nodes? Why or why not?

**Question 9.** Distinguish partial persistence from full persistence.

**Question 10.** When might full-array copying be a better choice than a persistent segment tree?

**Question 11.** Why does `frozen=True` not automatically guarantee all nested data inside a node is immutable?

**Question 12.** To support range updates with lazy propagation, what must be watched during path copying?

### Answer Hints

1. Persistent keeps old versions queryable after updates; mutable typically overwrites the current state.
2. Only one root-to-leaf path can change; a balanced tree has height O(log n), and other branches are shared.
3. `A0` has sum 20; `A1=[2,10,6,8]` has sum 26.
4. `root0` also sees the change through node B, breaking the old snapshot.
5. Created nodes never change, so every root pointing to them observes the same stable content.
6. Call `update` with `version=0`; the new root is appended as a new version ID without overwriting `roots[0]`.
7. `O(n+q log n)`.
8. No. Queries only read nodes and sum results.
9. Partial persistence allows reading all versions but only updating the latest version; full persistence allows updating from any version.
10. When `n` is small, `q` is small, or node/pointer overhead exceeds array-copying cost.
11. It prevents field reassignment, yet a mutable list/dict referenced from a field can still be mutated.
12. Every modified node or lazy tag must be cloned; never push tags by mutating shared nodes.

## Key Takeaways

A persistent segment tree maintains multiple versions of an array by storing a separate root for each version. Immutable nodes are never modified after creation; point updates use path copying to create new nodes along the path from root to leaf, while unchanged branches are shared with old versions.

For a sum segment tree over `n` elements, build takes O(n), range query takes O(log n), and point update creating a new version takes O(log n). After `q` updates, total memory is `O(n+q log n)`. Because `update` accepts any source root, the structure supports full persistence and can create history branches.

History guarantees depend on never mutating shared nodes. Use half-open intervals `[l,r)`, validate versions and indices, distinguish assignment from addition, and clone lazy tags/nodes properly if extending to range updates. Persistent segment trees fit when historical queries or multiple state branches are needed; if only the latest state is needed, a mutable segment tree is usually simpler.
