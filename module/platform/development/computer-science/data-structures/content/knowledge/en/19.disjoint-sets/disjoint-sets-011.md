# Limitations on Splitting Groups or Deleting Links

Disjoint Set Union (DSU), also called **Union-Find**, is highly effective when a problem only needs to merge two groups and query whether two elements belong to the same group. However, this structure has a fundamental limitation: it is designed for groups that only **merge together**, not for splitting an already-merged group or deleting an arbitrary link.

This limitation matters in graph problems. When adding an edge, DSU can merge two connected components. When deleting an edge, a component might stay connected via another path, or it might split into two components if the deleted edge is a bridge. Standard DSU stores only the partition into groups, so it lacks the information needed to distinguish these two cases.

This lesson belongs to the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to pick suitable structures. This lesson focuses on **limitations regarding splitting groups or deleting links**, covering the monotonic nature of merging, what information DSU retains, the difference between deleting an edge and splitting a component, rollback DSU, and options for dynamic connectivity.

After this lesson, you can:

- Describe how DSU stores a partition and supports monotonic merging.
- Explain why a `union` call cannot be reversed from current DSU state alone.
- Distinguish deleting a graph edge from splitting a group into two groups.
- Use path and cycle examples to see how deleting an edge may or may not increase the component count.
- Explain why path compression makes undoing harder.
- Implement a rollback DSU using union-by-size and no path compression.
- Describe how to solve offline dynamic connectivity using a segment tree over time.
- Recognize when an Euler Tour Tree, Link-Cut Tree, or general dynamic connectivity structure is required.

## 1. What Does DSU Store?

DSU manages a set of elements partitioned into **disjoint subsets**. Each element belongs to exactly one set. These sets are commonly called components or groups.

Two core operations:

- `find(x)`: returns the representative of the group containing `x`.
- `union(a, b)`: merges the group containing `a` and the group containing `b`; if already in the same group, state stays unchanged.

A common implementation uses a `parent` array:

- If `parent[x] == x`, `x` is the representative root of the group.
- Otherwise, `parent[x]` is `x`'s parent node in the DSU forest.
- Nodes with the same root belong to the same group.

With union-by-size and path compression, a sequence of `find`/`union` operations takes nearly constant amortized time, commonly denoted `O(α(n))`, where `α` is the extraordinarily slowly growing inverse Ackermann function.

### 1.1. Partition Example

Suppose the element set is `{A, B, C, D, E, F}`. After several unions, the partition might be:

```text
Group 1: {A, B, C}
Group 2: {D, E}
Group 3: {F}

find(A) = find(B) = find(C)
find(D) = find(E)
find(A) != find(D)
```

DSU can answer whether two elements are in the same group. It does not need to know whether A was connected directly to B, or A to C and C to B. Those details are not part of the information standard DSU commits to storing.

### 1.2. Two Invariants

A valid DSU must maintain:

1. **Acyclic parent forest:** following `parent` must eventually reach a root.
2. **One root per group:** two elements belong to the same group if and only if they share the same root.

`union(a,b)` finds both roots. If they differ, it links one root to the other according to the root-selection rule, reducing the group count by exactly one. If the two roots are already equal, no group changes.

## 2. Merging Is a Monotonic Operation

Standard DSU is designed for sequences of operations where groups can only **stay the same or grow larger**:

- `find` does not alter the partition.
- `union` can merge two groups into one.
- There is no standard operation to split one group into two groups.

Let `P_t` be the partition after operation `t`. A union only merges blocks of the partition together; it never splits any block. Hence the number of groups never increases:

```text
Before union: 3 groups
After union:  2 groups, or still 3 if already in the same group

The group count can only decrease or stay unchanged.
```

This is the **monotonic** property of DSU. When a problem only adds connectivity relationships, this property fits very well. When a problem must delete relationships or split groups, the operation model no longer matches standard DSU.

### 2.1. Why Can't We Simply Write `split(a,b)`?

Suppose `union(A,B)` merged `{A}` and `{B}` into `{A,B}`. If someone then calls `split(A,B)`, we would need to know:

- By which operation were A and B directly merged?
- Were any other members merged into the group afterward?
- Which sequence of unions formed the current group?
- Split along which relation: detach A from B, or divide the whole group into two specific halves?

Current DSU state only reveals that A and B share a root. It does not store full history and does not uniquely define how to divide the group.

Example of two histories:

```text
History 1:
union(A, B)
union(B, C)

History 2:
union(A, C)
union(C, B)

Both produce the same partition {A, B, C}.
Yet the operation histories differ.
```

Looking only at the final DSU state, we cannot uniquely recover which history occurred to reverse a specific union.

## 3. Why Can't a Union Be Reversed?

Consider merging two groups with representatives `ra` and `rb`. DSU might execute:

`parent[rb] = ra`

and update `ra`'s group size.

If no other operations occurred immediately afterward, we could save `rb` and the old size to undo it. Standard DSU, however, does not save that record. Furthermore, after many unions and path compressions, a single parent change can affect many elements.

### 3.1. Path Compression Alters Many Links

Example before `find(X)`:

```text
X -> P -> Q -> R
              ^
              root
```

After path compression:

```text
X -----> R
P -----> R
Q -----> R
```

The partition is unchanged, yet multiple parent pointers were modified. To roll back state, every parent modification caused by path compression would have to be logged as well, not just union changes.

That is why rollback DSU implementations usually **do not use path compression**. Union-by-size still keeps tree height `O(log n)`, enough for logarithmic worst-case `find` while keeping the number of logged undo changes small and clean.

### 3.2. Example of Lost Information

Suppose DSU reports `{A,B,C}` as one group. Both graphs below have the same connected component:

```text
Graph 1 — path:
A ---- B ---- C

Graph 2 — triangle:
    A
   / \
  B---C

The DSU partition for both is {A,B,C}.
```

Delete edge `A-B`:

- In the path graph, edge `A-B` is a bridge; the group splits into `{A}` and `{B,C}`.
- In the triangle graph, path `A-C-B` remains; all three vertices stay connected.

DSU stores the identical partition for both graphs, yet the outcome after edge deletion differs. Thus the current partition is insufficient to answer connectivity after an arbitrary edge deletion.

## 4. Deleting a Graph Edge Is Not Synonymous with Splitting a Group

This is the most important distinction when using DSU for graph problems.

- An **edge** is a direct relationship between two vertices in a graph.
- A **connected component** is a set of vertices with pairwise connecting paths.
- Deleting an edge splits a component only if that edge is a bridge in the component at the moment of deletion.

### 4.1. Edge Deletion That Does Not Split a Component

In a cycle:

```text
      A
     / \
    B---C
```

Delete edge `A-B`, yet path `A-C-B` still exists. The number of connected components stays unchanged.

### 4.2. Edge Deletion That Splits a Component

In a tree:

```text
A ---- B ---- C ---- D
```

Delete edge `B-C`, and the tree splits into two components `{A,B}` and `{C,D}`.

### 4.3. DSU Does Not Store the Original Edge List

DSU is not a copy of the graph. The `parent[x]` links are internal links to represent groups; they do not necessarily correspond to edges of the input graph.

When unioning two components, DSU selects one root as parent of the other. That choice may simply optimize tree height and does not reflect which edge connected the two components in the graph.

Therefore:

- Never delete `parent[x]` and treat it as deleting a graph edge.
- Never treat edges in the DSU forest as a spanning tree of the original graph.
- You cannot tell whether a graph edge is a bridge just by inspecting `parent`.

To support edge deletion, you must retain additional graph structure information or use dynamic connectivity algorithms.

## 5. When DSU Still Fits Well

DSU fits wonderfully when relationships are only added and never removed:

- Connecting network components over time.
- Checking whether two vertices belong to the same component after adding edges.
- Detecting cycle-forming edges while building a graph incrementally.
- Kruskal's algorithm: merging components when selecting MST edges.
- Grouping equivalents in classification problems.

In these problems, all unions can be processed in order and the partition only coarsens.

### 5.1. Many Queries Without Deletions

With `n` elements and `q` operations, using union-by-size + path compression:

- Initialization: `O(n)`.
- One `find` or `union`: `O(α(n))` amortized.
- Operation sequence: nearly linear `O((n+q) α(n))`.
- Space: `O(n)`.

If deletions or splits are introduced, these bounds no longer describe the full problem because standard DSU cannot execute those operations.

## 6. Solution 1: Storing History and Rollback DSU

If a problem needs to revert to a previous state in **last-in, first-out (LIFO)** order, a rollback DSU can be used.

Rollback DSU does not support deleting an arbitrary union in the middle of history. It supports undoing a **suffix of operations**, typically reverting to a saved snapshot.

### 6.1. Principles

1. Use union-by-size to bound tree height.
2. Omit path compression so `find` does not modify multiple links.
3. Before each successful union, push the values about to change onto history.
4. `snapshot()` returns the current history length.
5. `rollback(s)` restores changes one by one until history has length `s`.

With union-by-size, whenever a root becomes a child of another root, the size of its tree at least doubles. Therefore maximum height is `O(log n)`.

### 6.2. Python Implementation

```python
class RollbackDSU:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n
        # Each entry: (child_root, parent_root, old_parent_size).
        self.history: list[tuple[int, int, int]] = []

    def find(self, x: int) -> int:
        # Intentionally omit path compression for simple rollback.
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def snapshot(self) -> int:
        return len(self.history)

    def union(self, a: int, b: int) -> bool:
        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        # Attach smaller tree under larger tree.
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra

        self.history.append((rb, ra, self.size[ra]))
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.components -= 1
        return True

    def rollback(self, snap: int) -> None:
        if not 0 <= snap <= len(self.history):
            raise ValueError("Invalid snapshot")

        while len(self.history) > snap:
            child_root, parent_root, old_parent_size = (
                self.history.pop()
            )
            self.parent[child_root] = child_root
            self.size[parent_root] = old_parent_size
            self.components += 1

    def connected(self, a: int, b: int) -> bool:
        return self.find(a) == self.find(b)

    def component_size(self, x: int) -> int:
        return self.size[self.find(x)]
```

### 6.3. Snapshot and Rollback Example

```python
dsu = RollbackDSU(5)  # 0, 1, 2, 3, 4

dsu.union(0, 1)
base = dsu.snapshot()

dsu.union(1, 2)
dsu.union(3, 4)
assert dsu.connected(0, 2)
assert dsu.components == 2

dsu.rollback(base)
assert dsu.connected(0, 1)
assert not dsu.connected(0, 2)
assert not dsu.connected(3, 4)
assert dsu.components == 4
```

`base` represents the state after `union(0,1)`. Rollback undoes the two unions performed after the snapshot while keeping the union before the snapshot intact.

### 6.4. Complexity and Limitations

Without path compression and with union-by-size:

- `find`: `O(log n)` worst-case.
- `union`: `O(log n)` worst-case, given constant history-push cost.
- `snapshot`: `O(1)`.
- Each rollback: `O(k)` where `k` is the number of successful unions undone.
- History space: `O(u)` where `u` is the number of un-rolled-back successful unions.

Rollback only reverts to snapshots in reverse order. It cannot remove an arbitrary old edge and keep all operations that happened after it without recomputing affected states.

An integer snapshot is a history length, so it is only valid for reverting to a prefix still belonging to the current history branch. After rolling back and creating a new branch of operations, do not reuse an old snapshot from the discarded branch as if it were a unique state identifier.

### 6.5. Why Omit Path Compression Here?

Path compression can alter many `parent` entries in one `find`. To roll back accurately, every modified link must be logged and restored in exact order. That enlarges history and complicates analysis.

Union-by-size without path compression gives `O(log n)` height, fast enough for many offline algorithms. This is a deliberate trade-off: `find` is slightly slower than standard DSU in exchange for simple, cheap undo.

## 7. Solution 2: Offline Dynamic Connectivity via Segment Tree Over Time

An **offline dynamic connectivity** problem provides the full operation sequence upfront:

- Add an edge.
- Delete an edge.
- Query whether two vertices are still connected?

Because the entire history is known, we can determine each edge's active time interval and combine a segment tree over the time axis with rollback DSU.

### 7.1. Converting Edges into Active Intervals

Suppose edge `e` is added at time `l` and deleted at time `r`. We treat it as active over the half-open interval:

`[l, r)`.

That means the edge is active at times `l, l+1, ..., r-1`, and no longer active at `r`.

If the edge is never deleted before the end of the `Q` operations, its interval is `[l,Q)`.

For parallel edges between the same two vertices, distinguish them by edge ID or track multiple additions/deletions accordingly. Do not use only the pair `(u,v)` as a key if the graph allows parallel edges with separate lifetimes.

### 7.2. Placing Intervals into the Segment Tree

Each interval `[l,r)` is decomposed into `O(log Q)` segment tree nodes. The edge is stored at those nodes.

During a DFS of the segment tree:

1. Save a DSU snapshot upon entering the node.
2. Union all edges attached to the node.
3. If it is a leaf, answer queries at that time point.
4. If it is an internal node, DFS both children.
5. Roll back to the snapshot upon leaving the node.

Thanks to rollback, each DFS branch sees only the edges active over its corresponding time interval.

### 7.3. Processing Flow

```text
Edge active interval [l, r)
              |
              v
Decompose into O(log Q) segment tree nodes
              |
              v
Segment tree DFS
  - snapshot DSU
  - union node edges
  - recurse into both branches or answer at leaf
  - rollback snapshot
              |
              v
Answer connectivity at each time point
```

### 7.4. Pseudocode

```text
ADD_INTERVAL(tree, node, left, right, ql, qr, edge):
    if [left, right) does not intersect [ql, qr):
        return

    if [left, right) is completely inside [ql, qr):
        tree[node].append(edge)
        return

    mid = (left + right) // 2
    ADD_INTERVAL(tree, node*2, left, mid, ql, qr, edge)
    ADD_INTERVAL(tree, node*2+1, mid, right, ql, qr, edge)

DFS(node, left, right):
    snap = dsu.snapshot()

    for (u, v) in tree[node]:
        dsu.union(u, v)

    if right - left == 1:
        answer queries at time left
    else:
        mid = (left + right) // 2
        DFS(node*2, left, mid)
        DFS(node*2+1, mid, right)

    dsu.rollback(snap)
```

### 7.5. Complexity

Let:

- `Q`: number of time points/queries in the offline sequence.
- `A`: number of edge active intervals.
- `n`: number of vertices.

Each edge interval is stored in `O(log Q)` segment tree nodes, so total edge copies are `O(A log Q)`. Each union/find in rollback DSU takes `O(log n)` worst-case thanks to union-by-size without path compression.

A general bound:

- Time: `O((A log Q + Q) log n)`.
- Space: `O(A log Q + Q + n)`.

These bounds assume each connectivity query needs a constant number of `find` operations; if there are other query types, add their processing costs accordingly.

### 7.6. When Does the Offline Approach Fit?

- The entire add/remove/query sequence is known in advance.
- Connectivity must be answered across many historical time points.
- Immediate answers as each operation arrives online are not required.
- The number of active edge intervals and queries fits comfortably in a time segment tree.

If a system receives unexpected edge deletions and must respond immediately, this offline method does not apply unless queries can be deferred.

## 8. Solution 3: Online Dynamic Connectivity Structures

If online edge additions and deletions must be supported, structures storing more information than a DSU partition are needed.

### 8.1. If the Graph Is Always a Forest

If the graph is always a forest (acyclic), deleting an edge splits exactly one tree into two trees. Dynamic forest structures can be used:

- **Euler Tour Tree:** represents trees by Euler tours in a balanced search tree, supporting link/cut and component queries.
- **Link-Cut Tree:** supports link/cut and path queries in dynamic forests.

These structures handle operations on forests, where every pair of vertices in the same tree has a unique simple path.

### 8.2. If a General Graph Has Cycles

In a general graph, deleting a spanning-tree edge may split the spanning tree in two, yet another non-tree edge might reconnect both sides. The algorithm must find a **replacement edge** if one exists.

Therefore general dynamic connectivity must maintain:

- A spanning tree for each component.
- Non-tree edges.
- A mechanism to find a replacement edge when a tree edge is deleted.
- Hierarchical or tagging information to locate replacement edges efficiently.

Fully dynamic connectivity algorithms can use advanced structures such as the Holm–de Lichtenberg–Thorup algorithm family. This is a more advanced topic than basic DSU; it cannot be replaced by a simple `cut` on a `parent` array.

### 8.3. Choosing a Structure by Graph Type

| Problem | Suitable approach |
| --- | --- |
| Edge additions only, connectivity queries | Standard DSU |
| Edge additions and stack-based rollback | Rollback DSU |
| Add/remove/query fully known in advance | Time segment tree + rollback DSU |
| Graph always a forest, online link/cut needed | Euler Tour Tree or Link-Cut Tree |
| General graph, online add/remove | Fully dynamic connectivity |

## 9. Splitting Groups in Non-Graph Data

Sometimes "deleting a link" is not deleting a graph edge, but dividing a group of data into smaller groups.

Example:

```text
Member group:
{An, Bình, Chi, Dũng, Hà}

Request:
Split into {An, Bình, Chi}
and {Dũng, Hà}
```

DSU only stores same-group relations. It does not store member lists in a structure suited for arbitrary group splitting.

If group splitting is a core requirement, consider:

- Storing each group as a set/list or a splittable structure.
- Storing `group_id` per element and updating IDs for the split-off group.
- Using balanced trees/maps if ordered member lookup, insertion, and deletion are needed.
- Using bitsets if the element universe is small and bitwise set operations are fast.
- Using small-to-large merging to bound total element moves across appropriate merges/splits.

There is no single universal choice for all split semantics. Define precisely whether splitting is by an edge, by a member subset, by an attribute predicate, or by a user-specified partition.

## 10. Comparing Standard DSU, Rollback DSU, and Dynamic Connectivity

| Property | Standard DSU | Rollback DSU | Dynamic connectivity |
| --- | --- | --- | --- |
| Add edge/union | Yes | Yes | Yes |
| Same-component query | Yes | Yes | Yes |
| Undo latest unions by snapshot | Not built-in | Yes | Yes |
| Delete arbitrary edge | No | Not directly | Yes |
| Path compression | Yes | Usually no | Structure-dependent |
| Operation schedule | Usually online | Stack/snapshot-based | Offline or online |
| Complexity | Very low | Low–moderate | Moderate to very high |
| Best suited for | Merge-only | Backtracking, offline queries | General edge add/remove |

### 10.1. One Question to Pick the Right Model

Before choosing a structure, ask:

**"Do I want to undo the most recent merge operations, or do I want to delete an arbitrary relationship in the current data?"**

- If undoing a suffix of operations: rollback DSU may fit.
- If deleting arbitrary edges in a known sequence: offline dynamic connectivity may fit.
- If deleting arbitrary edges and needing immediate answers: online dynamic connectivity is required.
- If splitting groups by arbitrary member lists: a different group data model is needed.

## 11. Common Mistakes

| Mistake | Why it is wrong | How to avoid |
| --- | --- | --- |
| Thinking `union` has a natural inverse | DSU state does not store history and original relations | Store history if only stack-based rollback is needed |
| Deleting `parent[x]` to delete a graph edge | Parent links are internal structure, not necessarily graph edges | Store the graph or use dynamic connectivity |
| Assuming deleting an edge always splits a component | An alternate path may still exist | Check bridge status or use dynamic connectivity algorithms |
| Assuming identical partitions mean identical graphs | Different graphs share the same components | Keep an edge list if edges can be deleted |
| Using path compression in rollback DSU without logging | `find` also modifies parent; rollback fails to restore fully | Omit path compression or log every change |
| Rolling back to a snapshot outside current history | Can restore an invalid state branch | Use history-length snapshots and LIFO rollback |
| Using rollback DSU to delete an arbitrary old union | Rollback only drops an operation suffix | Use offline intervals or dynamic connectivity structures |
| Forgetting to distinguish parallel edges | One deletion may wrongly remove multiple edges | Use edge IDs or track add/delete counts |
| Treating Link-Cut Tree as a complete solution for all graphs | Link-Cut Tree manages forests, not replacement edges in general graphs | Distinguish dynamic forests from general dynamic connectivity |
| Picking DSU for groups requiring arbitrary split | DSU only supports monotonic merge | Choose set/map/bitset or a split-capable structure |

## 12. Practice Exercises

**Exercise 1 — Monotonicity.** Why can the number of groups in standard DSU only decrease or stay unchanged after each union?

**Exercise 2 — Non-Reversibility.** Can two different union histories produce the exact same final partition? Give an example and explain the consequence.

**Exercise 3 — Edge Deletion.** In a triangle `A-B-C-A`, does deleting edge `A-B` increase the number of connected components? Why?

**Exercise 4 — Bridges.** In path `A-B-C-D`, what components are formed by deleting edge `B-C`?

**Exercise 5 — Lost Information.** Why cannot `parent` links in DSU be treated as edges of the original graph?

**Exercise 6 — Rollback.** Why does rollback DSU usually use union-by-size but omit path compression?

**Exercise 7 — Snapshots.** After snapshot `s`, two successful unions are executed. When calling `rollback(s)`, what is restored? Are unions before the snapshot affected?

**Exercise 8 — Offline Connectivity.** An edge is active from time `l` until before `r`. Why is representing it as the interval `[l,r)` convenient for a time segment tree?

**Exercise 9 — Choosing a Solution.** A sequence of add/remove edge operations and connectivity queries is pre-recorded in a file before execution. Propose a structure and describe the main steps.

**Exercise 10 — Online Connectivity.** A server receives arbitrary edge deletions and must answer connectivity immediately. Why is rollback DSU insufficient? What type of solution is required?

**Exercise 11 — Group Splitting.** A membership app needs to split a group according to a user-specified member list. Why is DSU unsuitable? Propose an alternative data model.

**Exercise 12 — Classifying Operations.** Classify each scenario into standard DSU, rollback DSU, offline dynamic connectivity, dynamic forest, or general dynamic connectivity: (a) edge additions only; (b) undo most recent unions; (c) all deletions known upfront; (d) online forest link/cut; (e) general graph with online add/remove.

<details>
<summary>Suggested Answers</summary>

1. Union only merges two different groups into one; if both elements are already in the same group, nothing changes. No standard operation creates new groups.
2. Yes. `union(A,B); union(B,C)` and `union(A,C); union(C,B)` both produce `{A,B,C}`. Final state does not reveal which history occurred.
3. No. Path `A-C-B` still exists, so all three vertices remain in the same component.
4. Two components `{A,B}` and `{C,D}`.
5. Parent edges are chosen to represent leaders and optimize height; they may not exist in the input graph and can change due to path compression.
6. Union-by-size guarantees `O(log n)` height without modifying many parents. Path compression causes `find` to alter multiple links, forcing logging and restoration of all those changes.
7. The two unions after the snapshot are undone in reverse order; the state at the snapshot is restored. Unions before the snapshot remain intact.
8. The half-open interval captures the exact times the edge is active, excluding the deletion time. Intervals decompose into `O(log Q)` segment tree nodes without boundary overlap issues.
9. Use a segment tree over the time axis and rollback DSU: build active intervals per edge ID, attach edges to nodes covering each interval, DFS the time tree with snapshot/union/rollback, and answer queries at leaves.
10. Rollback only undoes a suffix of operations stack-wise; it cannot remove an arbitrary old edge while retaining subsequent updates. Online fully dynamic connectivity is required, maintaining spanning trees and replacement edges.
11. DSU does not store members in a way that supports arbitrary division and has no split operation. Use sets/lists, group IDs, balanced maps, or bitsets depending on scale and required operations.
12. (a) Standard DSU; (b) rollback DSU; (c) offline dynamic connectivity; (d) dynamic forest such as Euler Tour Tree/Link-Cut Tree; (e) general fully dynamic connectivity.

</details>

## 13. Key Takeaways

**Standard DSU is a structure for merge-only relationships.** It stores a partition into groups, not all graph edges or union history. Therefore you cannot delete an arbitrary edge or split a group merely by modifying the `parent` array.

If reverting to a snapshot in LIFO order is needed, use rollback DSU with union-by-size and usually no path compression. If the entire add/remove/query sequence is known upfront, a segment tree over time combined with rollback DSU can answer offline connectivity. If online edge deletions are needed in a forest, consider an Euler Tour Tree or Link-Cut Tree; if a general graph has cycles, fully dynamic connectivity with replacement-edge lookup is needed. Clarify exactly what "splitting a group" means before selecting a structure.
