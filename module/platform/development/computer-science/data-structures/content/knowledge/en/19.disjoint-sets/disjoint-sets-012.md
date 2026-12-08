# Rollback DSU and Why Path Compression Is Usually Omitted

A system needs to answer connectivity queries at different points in time: are two machines connected, when was an edge added, and when an edge is removed, how do later queries change? Standard DSU runs very fast when only merging groups, yet has no group-splitting operation. In certain problems, edge additions and deletions can be handled by **offline processing over time intervals**, combining DSU with undo capability.

**Rollback DSU** (or DSU with rollback) records the structural changes produced by each merge. We capture a checkpoint via the history stack length, perform a series of unions, and revert to that checkpoint by restoring changes in reverse order. A common implementation uses **union by size without path compression**. Trees then have O(log n) height, find stays fast, and each successful merge only needs to record a constant amount of information.

This lesson belongs to the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on recording history, creating snapshots, LIFO rollback, why path compression is normally omitted in this variant, and applications to offline dynamic connectivity queries where the full timeline is known in advance.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why standard DSU does not support splitting a group after unioning.
2. Describe the rollback idea: logging changes and undoing them in reverse order.
3. State the invariants of the parent forest, root size, and component count in rollback DSU.
4. Create snapshots using history length and restore state to that snapshot.
5. Explain why rollback DSU usually pairs union by size with non-compressing find.
6. Implement rollback DSU in Python with union, find, connected, snapshot, and rollback.
7. Handle no-op unions and nested snapshots.
8. Analyze O(log n) find/union, O(1) snapshot, and O(t) rollback for t merges to undo.
9. Use a segment tree over the time axis to process edges with active intervals offline.
10. Distinguish rollback DSU from persistent DSU and online dynamic connectivity algorithms.

## 2. Why Is Standard DSU Hard to Undo?

### 2.1. Standard DSU Only Moves Forward Toward Merging

Standard DSU starts with n singleton groups. Each successful union merges two groups into one. The component count drops by one and never rises back up.

~~~text
Initially:
{A}  {B}  {C}  {D}

union(A, B):
{A, B}  {C}  {D}

union(B, C):
{A, B, C}  {D}
~~~

After two unions, DSU knows A, B, and C belong to the same group. However, if the application asks to delete relation B—C to separate {A, B} from {C}, DSU does not know what to do.

### 2.2. The Parent Forest Is Not the Original Graph

Parent links are merely a way to represent group leaders. They do not map one-to-one with actual edges added to a graph.

For example, a graph with edges:

~~~text
A --- B --- C
 \_________/
~~~

All three vertices belong to one component. DSU may represent it as a parent tree rooted at A, yet this tree does not store all three original edges. If edge B—C is deleted, the component remains connected via A—C; if edge A—C is deleted, the component remains connected via A—B—C. Inspecting the parent forest alone cannot determine the outcome of those deletions.

### 2.3. Path Compression Makes Restoration More Complex

In standard DSU, find may modify parent pointers of multiple nodes to compress paths:

~~~text
Before find:
A
|
B
|
C
|
D

After find(D):
    A
  / | \
 B  C  D
~~~

These changes only aim to speed up future lookups without altering the partition. Yet if rollback is needed, every parent overwrite must be logged so it can be restored accurately.

A sequence of finds can generate many history entries even without a single union. When backtracking across a branch later, those path-compression updates must also be reversed in exact order.

**Path compression is not impossible in every rollback structure.** Each of its changes can be logged. However, doing so enlarges history, turns find into a write operation, and complicates analyzing amortized benefits across repeated rollbacks. Common rollback DSU omits path compression so each successful union logs only one small record, while find leaves state completely untouched.

## 3. The Rollback Idea: Logging Change History

### 3.1. What Does Each Successful Union Change?

Use union by size. When merging two roots:

- Select the root of the larger tree as the new root.
- Change the parent of the smaller tree's root to point to the larger tree's root.
- Add to the larger root's size.
- Decrement component count by one.

Suppose root A has size 3 and root B has size 2:

~~~text
Before:
parent[A] = A, size[A] = 3
parent[B] = B, size[B] = 2
components = 4

After union(A, B):
parent[B] = A
size[A] = 5
components = 3
~~~

To undo, we only need to know that root B was attached under root A and A's old size. When undoing, we make B its own root again, restore size[A], and increment component count.

We do not need to record every node in the two trees because union changes only one root's parent; other links stay untouched.

### 3.2. History Stack

On each successful union, push a record onto a stack:

~~~text
history:
[
  (child_root=B, parent_root=A, old_parent_size=3),
  ...
]
~~~

When rolling back, pop the last record first:

1. Restore child_root to be its own root again.
2. Restore parent_root's size.
3. Increment component count.
4. Continue until history reaches the requested snapshot length.

Reverse order is mandatory. If the second union depended on the outcome of the first union, the second union must be undone before the first union.

### 3.3. Why Log Only Successful Unions?

If find(a) == find(b), union modifies neither parent, size, nor component count. In an implementation where snapshots are history lengths, no record needs to be logged for this operation.

That means a snapshot represents **structural state**, not the number of times the union API was called. If an application needs to undo exact call counts, including unsuccessful unions, it can push a marker for no-op calls. This lesson uses the state-checkpoint model and skips no-ops.

## 4. Snapshots and the LIFO Rule

### 4.1. What Is a Snapshot?

A snapshot saves the current length of the history stack:

\[
snapshot()=|history|.
\]

Example:

~~~text
history has 3 records

snapshot() returns 3
~~~

We can perform more unions, growing history to 5. Calling rollback(3) undoes the 5th and 4th records, returning DSU to its state at the snapshot.

A snapshot does not need to copy the entire parent and size arrays; it is just an integer.

### 4.2. Two-Checkpoint Example

~~~text
State S0:
{0} {1} {2} {3} {4}
history length = 0
s0 = snapshot() = 0

union(0, 1)
State S1:
{0,1} {2} {3} {4}
history length = 1
s1 = snapshot() = 1

union(1, 2)
State S2:
{0,1,2} {3} {4}
history length = 2

rollback(s1)
Back to S1:
{0,1} {2} {3} {4}
history length = 1

rollback(s0)
Back to S0:
{0} {1} {2} {3} {4}
history length = 0
~~~

### 4.3. Nested Snapshots

Snapshots can be taken inside a branch of work:

~~~text
base = snapshot()
union(A, B)

branch = snapshot()
union(B, C)
union(D, E)

rollback(branch)
~~~

After rollback(branch), union(A, B) remains; the two unions after branch are undone. Calling rollback(base) afterward will undo union(A, B) as well.

This is stack-based usage: the inner checkpoint must be restored before the outer checkpoint if reverting across both.

### 4.4. Past Checkpoints Are No Longer Independent Versions

A snapshot is merely the history length at a given instant. Once you roll back past that checkpoint and start a new branch of unions, the same integer can represent a different state.

Therefore, do not treat a snapshot number as an immutable version ID usable forever. It is meaningful only while its corresponding history prefix remains intact. Rollback DSU supports LIFO nested checkpoints; it does not retain all old versions for arbitrary access.

## 5. Why Usually Use Union by Size While Omitting Path Compression?

### 5.1. Union by Size Still Controls Height

When the smaller tree's root is attached under the larger tree's root, the size of the component containing every node in the smaller tree at least doubles. Thus a node can increase in depth at most O(log n) times.

Result:

\[
height(DSU)=O(\log n).
\]

Even without path compression, find traverses at most O(log n) parent pointers.

### 5.2. Non-Compressing Find Is Read-Only

In rollback DSU, find is implemented as:

~~~python
def find(self, x):
    while self.parent[x] != x:
        x = self.parent[x]
    return x
~~~

The function never reassigns parent. Consequently:

- Find adds no records to history.
- Find requires no rollback.
- Snapshots are unaffected by read-only queries.
- One history record corresponds to one successful union.

### 5.3. Comparing the Two Approaches

| Feature | Standard fully optimized DSU | Common rollback DSU |
| --- | --- | --- |
| Union policy | Size or rank | Size or rank |
| Path compression | Yes | Usually no |
| Find | O(α(n)) amortized | O(log n) worst-case |
| Union | O(α(n)) amortized | O(log n) worst-case |
| Does find modify parent? | Potentially yes | No |
| History to log | None if no rollback | O(1) per successful union |
| Rollback | Not built-in | Yes, via LIFO snapshots |

Rollback DSU trades slightly slower finds for manageable history and predictable undo operations.

### 5.4. Can Path Compression Be Used with Logging?

In principle, yes. Each time find modifies a node's parent, log the old value; rollback restores each change in reverse order.

However, this approach has consequences:

- A single find can generate multiple history records.
- History space depends on both the number of finds and path lengths.
- After rolling back and taking another branch, earlier compression updates may have to be redone.
- The familiar amortized bound of path-compressing DSU does not automatically carry over unchanged across histories with many undos.

In problems using a segment tree over time, union by size without path compression is usually fast enough and much simpler. Add logged compression only when a separate analysis proves the trade-off worthwhile.

## 6. Implementing Rollback DSU in Python

The example below uses:

- Integer elements from 0 to n−1.
- Union by size.
- Find without path compression.
- History logging only successful unions.
- Snapshots as history length.

### 6.1. The RollbackDSU Class

~~~python
class RollbackDSU:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.component_count = n

        # Each record: (child_root, parent_root, old_parent_size).
        self.history = []

    def _check(self, x):
        if not isinstance(x, int) or not 0 <= x < len(self.parent):
            raise IndexError(f"element out of range: {x}")

    def find(self, x):
        self._check(x)

        # Intentionally omit path compression: find does not mutate state.
        while self.parent[x] != x:
            x = self.parent[x]

        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            # No state change, so no history entry needed.
            return False

        # Larger tree's root becomes parent.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.history.append(
            (root_b, root_a, self.size[root_a])
        )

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

    def snapshot(self):
        return len(self.history)

    def rollback(self, snapshot):
        if not isinstance(snapshot, int):
            raise TypeError("snapshot must be an integer")

        if snapshot < 0 or snapshot > len(self.history):
            raise ValueError("snapshot not in current history")

        while len(self.history) > snapshot:
            child_root, parent_root, old_parent_size = self.history.pop()

            # Restore child as root of its own tree.
            self.parent[child_root] = child_root

            # Restore size of the receiving root.
            self.size[parent_root] = old_parent_size

            # One successful union has been undone.
            self.component_count += 1

    def validate(self):
        """Check parent forest, root sizes, and component count."""
        n = len(self.parent)
        roots = 0
        root_sizes = {}

        for x in range(n):
            seen = set()
            current = x

            while self.parent[current] != current:
                if current in seen:
                    return False
                seen.add(current)
                current = self.parent[current]

            root_sizes[current] = root_sizes.get(current, 0) + 1

        for root, actual_size in root_sizes.items():
            roots += 1
            if self.size[root] != actual_size:
                return False

        return roots == self.component_count
~~~

The validate method can take O(n log n) under union-by-size bounds if finding roots separately for each element; it is intended for testing/debugging, not frequent calls in production. The validator can be optimized by tallying node counts per root in a single pass if needed.

### 6.2. Snapshot and Rollback Example

~~~python
dsu = RollbackDSU(5)

s0 = dsu.snapshot()
assert s0 == 0
assert dsu.count() == 5

assert dsu.union(0, 1) is True
s1 = dsu.snapshot()

assert dsu.union(1, 2) is True
assert dsu.union(3, 4) is True

assert dsu.connected(0, 2) is True
assert dsu.connected(3, 4) is True
assert dsu.count() == 2
assert dsu.validate()

# Roll back to right after union(0, 1).
dsu.rollback(s1)

assert dsu.connected(0, 1) is True
assert dsu.connected(0, 2) is False
assert dsu.connected(3, 4) is False
assert dsu.count() == 4
assert dsu.validate()

# Roll back completely to initial state.
dsu.rollback(s0)

assert dsu.count() == 5
assert all(dsu.component_size(x) == 1 for x in range(5))
assert dsu.validate()
~~~

### 6.3. Failed Unions Create No History

~~~python
dsu = RollbackDSU(3)

dsu.union(0, 1)
checkpoint = dsu.snapshot()

# 0 and 1 are already in the same group.
assert dsu.union(0, 1) is False
assert dsu.snapshot() == checkpoint

# Rolling back to checkpoint leaves group {0,1} intact.
dsu.rollback(checkpoint)
assert dsu.connected(0, 1) is True
~~~

This is consistent because checkpoints measure successful structural changes, not the number of union calls made.

### 6.4. Nested Snapshots

~~~python
dsu = RollbackDSU(4)

base = dsu.snapshot()
dsu.union(0, 1)

outer = dsu.snapshot()
dsu.union(1, 2)

inner = dsu.snapshot()
dsu.union(2, 3)

assert dsu.count() == 1

dsu.rollback(inner)
assert dsu.connected(0, 2) is True
assert dsu.connected(0, 3) is False
assert dsu.count() == 2

dsu.rollback(outer)
assert dsu.connected(0, 1) is True
assert dsu.connected(0, 2) is False
assert dsu.count() == 3

dsu.rollback(base)
assert dsu.count() == 4
assert dsu.validate()
~~~

## 7. Proving Rollback Restores Exact State

### 7.1. Pre-Union Invariant

Before a successful union, assume:

- root A and root B are two distinct roots.
- size[A] and size[B] are the exact sizes of the two components.
- component_count is the number of roots in the forest.

We select the larger root as parent and log the child root, parent root, and old size of the parent.

### 7.2. Post-Union Invariant

After attaching B under A:

- B is no longer a root.
- A represents the union of the two components.
- size[A] equals A's old size plus size[B].
- Number of roots decreases by exactly one.
- Membership of elements in each component is preserved.

A successful union therefore creates exactly one record containing enough information to reverse the change.

### 7.3. Reversing a Record

During rollback:

- Set parent[B] = B so B becomes a root again.
- Restore size[A] to its pre-union value.
- Increment component_count by one.

size[B] does not need to be logged because union never modifies the attached root's size. If later unions touched A or B, they are undone first due to LIFO order; thus when processing an older union's record, dependent values have already returned to their proper state.

### 7.4. Proof by Induction on the Number of Undone Records

- If zero records need undoing, current state is already the state at the snapshot.
- Suppose the last t−1 records are undone properly. The t-th record to reverse is the most recent remaining successful union.
- Unions occurring after it have already been undone, so the two roots and old size in the record again have their exact pre-union meanings.
- The three updates to parent, size, and component_count restore the state right before that union.

Hence after undoing t records, DSU returns to the exact state when history had length `snapshot`.

## 8. Complexity of Rollback DSU

Let n be the number of elements, u be the number of successful unions currently in history, and t be the number of unions to undo.

| Operation | Complexity | Explanation |
| --- | --- | --- |
| Initialization | O(n) | Create parent and size |
| Find | O(log n) worst-case | Union by size bounds height |
| Union | O(log n) worst-case | Two finds and one O(1) log entry |
| Connected | O(log n) worst-case | Two finds |
| Snapshot | O(1) | Return history length |
| Rollback | O(t) | Each record popped and restored in O(1) |
| DSU space | O(n + u) | Arrays plus un-undone union history |

### 8.1. Why Is Find O(log n) Without Path Compression?

Union by size ensures that whenever a node becomes a child of another root, the size of the component containing it at least doubles. A node cannot belong to a component larger than n elements, so its depth is at most O(log n).

Find walks a path from the node to the root; path length is at most O(log n).

### 8.2. Rollback Is O(t), Not O(log n)

Each successful union logs one record. Undoing one record takes a few assignments and an addition/subtraction, i.e., O(1). If t unions must be undone, total cost is O(t).

You cannot expect to roll back to an old checkpoint without processing changes after that checkpoint; those records must be popped in reverse order.

### 8.3. History Space Depends on the Current Branch

History only keeps unions not yet undone. When rolling back, popped records are removed from the stack. If one branch performs many unions and then rolls back, the next branch can reuse that history capacity.

In a DFS over a time segment tree, history typically holds only the unions active along the path from the segment tree root to the current node, not all unions ever attempted during the entire run.

## 9. Application: Connectivity Queries with Edge Additions and Deletions

### 9.1. The Dynamic Connectivity Problem

Given an undirected graph with n vertices, over time the system receives events:

- Add edge (u, v).
- Delete a previously added edge.
- Query whether u and v are still connected.

Standard DSU handles edge additions well, but does not directly handle edge deletions. Rollback DSU solves the **offline** version of the problem: the entire event/query sequence is known upfront, so we can determine each edge's active time interval.

### 9.2. Active Interval of an Edge

Suppose edge e is added at time l and deleted at time r. We say the edge is active on the half-open interval:

\[
[l,r).
\]

It is present in states at times l, l+1, ..., r−1, and absent from r onward.

If the edge is never deleted within the timeline, its active interval ends at Q, where Q is the number of query timestamps.

Using half-open intervals makes boundaries clean: an edge deleted at time r is no longer used for a query at r if query state is defined after processing the deletion event at that time.

### 9.3. Timeline Example

Suppose states are observed after each event:

~~~text
t=0: add(A, B)
t=1: query(A, B)       -> connected
t=2: add(B, C)
t=3: query(A, C)       -> connected
t=4: remove(A, B)
t=5: query(A, C)       -> disconnected
~~~

According to query timestamps after processing updates:

- Edge A—B is active at times 1, 2, 3, i.e. [1, 4).
- Edge B—C is active at times 3, 4, 5, i.e. [3, 6).

At t=1 only A—B exists; at t=3 both edges exist; at t=5 only B—C remains.

### 9.4. Why Can't We Just Call Union and Roll Back on Deletion?

In an online sequence, a remove operation may target an edge added before many other unions. Later unions may depend on components built by multiple edges. There is no simple undo for just the deleted edge if later unions have layered on top of that state.

The offline idea organizes edges by their active time intervals, then traverses those intervals hierarchically. Snapshot/rollback ensures each branch sees only the edges active along that branch.

## 10. Segment Tree Over the Time Axis

### 10.1. Decomposing an Interval into Nodes

Build a segment tree over timestamps 0 to Q−1. Each node represents a contiguous time segment.

An active interval [l, r) can be decomposed into O(1 + log Q) disjoint segment tree segments. Store the edge at the nodes representing those segments.

When DFS walks from the root down to a time leaf t:

- Edges stored at the root are active across the entire timeline.
- Edges stored at child nodes are active over the corresponding sub-segments.
- The set of edges along the path from root to leaf t is exactly the set of edges active at time t.

### 10.2. DFS Combined with Snapshot and Rollback

At each segment tree node:

1. Take a DSU snapshot.
2. Union all edges stored at the current node.
3. If it is a time leaf, answer queries at that timestamp.
4. Otherwise, DFS both children.
5. Roll back to the snapshot before leaving the node.

~~~text
DFS(node, interval):
    checkpoint = dsu.snapshot()

    for each edge in node.edges:
        dsu.union(edge.u, edge.v)

    if node is a time leaf:
        answer queries at this timestamp
    else:
        DFS(node.left)
        DFS(node.right)

    dsu.rollback(checkpoint)
~~~

When DFS moves from the left branch to the right branch, edges active only in the left branch have already been rolled back. The right branch starts from the common parent state, avoiding contamination from the left branch's edges.

### 10.3. Visualizing the Time Tree

~~~text
                  [0, 8)
                 /      \
             [0, 4)    [4, 8)
             /   \      /   \
          [0,2) [2,4) [4,6) [6,8)

Each edge is placed at segments covering its exact active interval.
DFS applies edges on entry, then rolls back on exit.
~~~

An edge may be stored at several segment tree nodes, yet along any root-to-leaf path it is applied at most once when interval decomposition is standard.

## 11. Pseudocode for Offline Dynamic Connectivity

~~~text
BUILD_SEGMENT_TREE(Q)

for each edge (u, v) active on [l, r):
    ADD_INTERVAL_TO_SEGMENT_TREE([l, r), (u, v))

DFS(node, left, right):
    checkpoint = dsu.snapshot()

    for (u, v) in node.edges:
        dsu.union(u, v)

    if right - left == 1:
        for query (a, b) at time left:
            answer[query.id] = dsu.connected(a, b)
    else:
        mid = (left + right) // 2
        DFS(node.left, left, mid)
        DFS(node.right, mid, right)

    dsu.rollback(checkpoint)
~~~

This is an offline algorithm: active intervals and queries must be known beforehand to build the segment tree. When answering queries at a leaf, the DSU holds the exact edges active at that timestamp.

### 11.1. Interval Input Example

Suppose there are 6 query timestamps and three vertices 0, 1, 2:

~~~text
Edge 0--1 active on [1, 4)
Edge 1--2 active on [3, 6)

Queries:
time 1: connected(0, 1) -> True
time 3: connected(0, 2) -> True
time 5: connected(0, 2) -> False
~~~

At time 5, edge 0—1 has expired; only 1—2 remains. The DSU at time leaf 5 contains only edge 1—2, so it returns False.

## 12. Time Segment Tree Code Example

The code below takes:

- n: number of vertices.
- q: number of query timestamps.
- edge_intervals: list of (left, right, u, v) with half-open active intervals.
- queries: list of (time, u, v, query_id).

The function assumes the `RollbackDSU` class from section 6 is already defined.

~~~python
def offline_connectivity(n, q, edge_intervals, queries):
    if q < 0:
        raise ValueError("q must be non-negative")

    edge_intervals = list(edge_intervals)
    queries = list(queries)

    for left, right, u, v in edge_intervals:
        if not 0 <= left <= right <= q:
            raise ValueError("invalid active interval")

    if q == 0:
        if queries:
            raise ValueError("no timestamps available to query")
        return {}

    tree = [[] for _ in range(4 * q)]
    queries_at = [[] for _ in range(q)]

    def add_interval(node, left, right, ql, qr, edge):
        if qr <= left or right <= ql:
            return

        if ql <= left and right <= qr:
            tree[node].append(edge)
            return

        mid = (left + right) // 2

        if ql < mid:
            add_interval(node * 2, left, mid, ql, qr, edge)

        if mid < qr:
            add_interval(node * 2 + 1, mid, right, ql, qr, edge)

    for left, right, u, v in edge_intervals:
        if left < right:
            add_interval(1, 0, q, left, right, (u, v))

    for time, u, v, query_id in queries:
        if not 0 <= time < q:
            raise ValueError("query time out of range")
        queries_at[time].append((u, v, query_id))

    dsu = RollbackDSU(n)
    answers = {}

    def dfs(node, left, right):
        checkpoint = dsu.snapshot()

        for u, v in tree[node]:
            dsu.union(u, v)

        if right - left == 1:
            for u, v, query_id in queries_at[left]:
                answers[query_id] = dsu.connected(u, v)
        else:
            mid = (left + right) // 2
            dfs(node * 2, left, mid)
            dfs(node * 2 + 1, mid, right)

        dsu.rollback(checkpoint)

    dfs(1, 0, q)
    return answers
~~~

Example:

~~~python
intervals = [
    (1, 4, 0, 1),  # Edge 0--1 active at times 1, 2, 3.
    (3, 6, 1, 2),  # Edge 1--2 active at times 3, 4, 5.
]

queries = [
    (1, 0, 1, "q1"),
    (3, 0, 2, "q2"),
    (5, 0, 2, "q3"),
]

answers = offline_connectivity(3, 6, intervals, queries)

assert answers == {
    "q1": True,
    "q2": True,
    "q3": False,
}
~~~

This illustrates the algorithm. A production application must also convert add/remove event streams into exact active intervals, handle repeated additions of the same edge, parallel edge IDs, and rules for when queries observe updates.

## 13. Complexity Analysis of Offline Dynamic Connectivity

Let:

- n: number of vertices.
- Q: number of timestamps.
- M: number of edge active intervals.
- R: number of connectivity queries.
- O(1 + log Q): number of segment tree nodes used to represent one active interval.

### 13.1. Edge Additions into the Segment Tree

Each interval [l, r) is decomposed into O(log Q) segment tree segments. Total edge records stored across nodes is:

\[
O(M(1+\log Q)).
\]

### 13.2. DSU Cost

Each edge record in the segment tree is applied once during DFS. Rollback DSU uses union by size without path compression:

- One union: O(log n) worst-case.
- One connected query: O(log n) worst-case.
- Undoing one successful union: O(1).

Thus edge processing takes:

\[
O(M(1+\log Q)\log n).
\]

Queries take:

\[
O(R\log n).
\]

### 13.3. Total Time and Space

Total time:

\[
O((M(1+\log Q)+R)\log n+Q).
\]

Segment tree space storing edges is O(M(1 + log Q) + Q); DSU uses O(n) for parent/size and at most O(n) successful unions on an active state because an n-vertex forest has at most n−1 merging edges. Total space is of order:

\[
O(M(1+\log Q)+Q+n).
\]

These upper bounds exclude input/output parsing and storing R query results; if keeping all answers in a dictionary, output takes an extra O(R).

## 14. How Does Rollback DSU Differ from Persistent DSU?

Both concepts relate to multiple states, yet their semantics differ.

| Criterion | Rollback DSU | Persistent DSU |
| --- | --- | --- |
| State | One mutable current state | Multiple versions retained |
| How to revert | Undo changes in LIFO order | Directly access old versions |
| Branching | Execute branch, roll back, then try another | Can hold multiple branches simultaneously |
| History | Change stack | Versioned structure / persistent nodes |
| Space | Mainly un-rolled-back changes | Can grow with versions and updates |
| Typical applications | DFS backtracking, segment tree over time | Querying many historical versions |

Rollback DSU does not hold all states simultaneously. Upon rollback, changes from the traversed branch are removed from current state. Persistent DSU requires a representation where updates create new versions while old versions remain accessible; that is a different design.

## 15. Limitations of Rollback DSU

### 15.1. Rollback Is Not Arbitrary Online Edge Deletion

Rollback only reverts to a checkpoint in LIFO order. It cannot take an arbitrary edge and remove that single edge's effect from current state.

To handle pre-known add/remove sequences, convert each edge to an active interval and use a segment tree over time. To respond immediately to arbitrary online updates without knowing the future, specialized online dynamic connectivity structures are required.

### 15.2. No Path Compression in the Common Variant

Find is O(log n) instead of O(α(n)) amortized. For most problems using a segment tree over time, this logarithmic bound is sufficient and keeps history compact.

### 15.3. Rollback Order Must Be LIFO

You cannot undo an older union before a newer union if later operations depend on it. To roll back a branch, restore the corresponding snapshot and discard all changes after that checkpoint.

### 15.4. Only Manages Equivalence Relations

Rollback DSU still only answers whether two elements belong to the same component. It does not store concrete paths, distances, edge lists, or directed reachability.

### 15.5. Extra Metadata Must Also Be Logged

If each component carries extra total weight, min/max, parity, or another property, union may modify metadata fields at the root. Every modified field must have its old value saved in history so rollback restores completely.

A safe rule is: **every mutation affecting observable state must be logged**. Forgetting one field can leave parent accurate while metadata after rollback is wrong.

## 16. Common Implementation Mistakes

**Mistake 1 — Using path compression without logging.** Find mutates parent; rollback will fail to restore earlier state.

**Mistake 2 — Thinking rollback DSU does not need union by size.** Without path compression, union by size keeps height O(log n); dropping both optimizations can make find O(n).

**Mistake 3 — Logging the entire array state for every union.** Unnecessary; union by size modifies only one parent, one root's size, and component count.

**Mistake 4 — Not saving the parent root's old size.** When undoing, component size cannot be restored accurately.

**Mistake 5 — Undoing in forward order.** Pop history from the end back to the snapshot because later unions may depend on earlier unions.

**Mistake 6 — Forgetting to increment component count on rollback.** Each successful union decreases components by one; undo must increment it back by one.

**Mistake 7 — Logging history on same-group unions inconsistently.** You may push a no-op marker if counting calls; if snapshots are history length of successful unions, skipping no-ops is also valid. Never mix both semantics.

**Mistake 8 — Treating snapshots as permanent version IDs.** A snapshot is only the length of the current history prefix; after rolling back and branching, old numbers can represent different states.

**Mistake 9 — Deleting an edge directly by rolling back the latest union.** The latest union may not correspond to the edge being deleted; use active intervals or an appropriate dynamic connectivity algorithm.

**Mistake 10 — Wrong active-interval boundary convention.** Define clearly which query timestamps see an edge; half-open intervals [l,r) avoid including the deletion timestamp.

**Mistake 11 — Forgetting to roll back after traversing a segment tree branch.** Edges from the left branch can leak into the right branch and corrupt queries.

**Mistake 12 — Writing metadata while forgetting to save old values.** All fields modified by union must be restored on undo.

**Mistake 13 — Thinking rollback DSU solves online dynamic connectivity.** The time segment tree method requires knowing active intervals upfront; online problems require different structures.

**Mistake 14 — Confusing rollback with persistence.** Rollback removes the old branch's state from current state; persistence keeps multiple versions independently accessible.

## 17. Practice Exercises with Answers

Use a DSU with 5 elements, initially each a singleton group. History logs only successful unions.

### Exercise 1 — Initial Snapshot

Immediately after initialization, what does snapshot() return?

**Answer:** 0 because history has no records yet.

### Exercise 2 — Successful Union

Call union(0,1), then snapshot. How many records are in history?

**Answer:** 1. One successful union creates one undo record.

### Exercise 3 — No-Op Union

After union(0,1), call union(1,0). Does history grow?

**Answer:** No. Both elements already share the same root so no state changed.

### Exercise 4 — Single-Step Rollback

Execute union(0,1), take snapshot s1; then union(1,2), then rollback(s1). Which pairs remain connected?

**Answer:** 0 and 1 remain connected; 2 returns to its own singleton group.

### Exercise 5 — Nested Snapshots

Take base, union(0,1), take inner, union(1,2), rollback(inner). Which state is preserved?

**Answer:** Group {0,1} is preserved; 2 returns to its own singleton group.

### Exercise 6 — Why Omit Path Compression?

What property does omitting path compression in rollback DSU find guarantee?

**Answer:** Find does not modify parent and creates no changes needing logging; history only needs to record union changes.

### Exercise 7 — Union by Size

Why does union by size bound height to O(log n) even without path compression?

**Answer:** Each time a node increases in depth, its component size at least doubles; size is at most n so depth increases occur at most O(log n) times.

### Exercise 8 — Rollback Cost

If there are t successful unions after a snapshot, how much does rolling back to the snapshot cost?

**Answer:** O(t), because each record is popped and restored in O(1).

### Exercise 9 — Why LIFO?

If B is unioned under A, and then A's component is merged with C, why must the second union be undone first?

**Answer:** Because the later union may alter the root or size related to the earlier union. Undoing in reverse order restores each record's exact prior state.

### Exercise 10 — Edge Active Over Time

An edge is added before query timestamp 2 and deleted after query timestamp 5. Using half-open intervals over query timestamps, what is the active interval?

**Answer:** [2,6) if the edge is present at timestamps 2, 3, 4, 5 and absent at timestamp 6. Clarify exact query observation timing.

### Exercise 11 — Segment Tree Over Time

Why is an active interval stored in O(log Q) segment tree nodes?

**Answer:** A contiguous segment can be decomposed into O(1 + log Q) standard disjoint segments in the segment tree.

### Exercise 12 — Rollback Between Two Branches

After finishing DFS on the left branch of the segment tree, why must we roll back before DFS on the right branch?

**Answer:** So edges active only in the left branch do not affect queries in the right branch. The right branch must start from the shared parent state.

### Exercise 13 — Rollback and Persistence

An application needs simultaneous access to 10 historical DSU versions without discarding current state. Is rollback DSU directly suitable?

**Answer:** No. Rollback DSU keeps one mutable state and undoes LIFO; persistent DSU or another versioning approach is required.

### Exercise 14 — Online Dynamic Connectivity

A server receives arbitrary edge add/remove requests and must answer queries immediately without knowing future events. Does the time segment tree apply directly?

**Answer:** No. That approach requires knowing active intervals upfront; online problems need specialized dynamic connectivity structures or another suitable strategy.

## 18. Rollback DSU Design Workflow

Before choosing rollback DSU, check:

1. **Is undo needed?** If relationships are only added without backtracking, standard DSU with path compression is usually better.
2. **Is undo LIFO?** If yes, snapshots and a history stack are a natural model.
3. **Can union by size/rank be used?** This is required for O(log n) find when omitting path compression.
4. **Is find allowed to mutate state?** In the common variant, find must be read-only.
5. **Which fields does each mutation modify?** Log parent, size, and all relevant metadata.
6. **What does a snapshot represent?** Clearly choose history length or operation count; this lesson uses history length of successful unions.
7. **Are there no-op unions?** Decide whether to log a marker or skip; never mix both semantics.
8. **Which checkpoint is rolled back to?** Ensure the checkpoint still belongs to the current history prefix.
9. **Can it be processed offline?** If active intervals are known upfront, a segment tree over time is a common choice.
10. **Must old states coexist simultaneously?** If yes, consider persistence instead of rollback.
11. **Are there online edge deletions?** If yes, rollback DSU alone is insufficient.
12. **Measure cost accurately:** find/union O(log n), rollback O(number of successful unions undone), history O(un-rolled-back unions).

## 19. Summary

Rollback DSU extends DSU with a **change history stack**. Each successful union records the child root, parent root, and old size; snapshot saves the history length; rollback pops records in reverse order to restore parent, size, and component count.

Rollback DSU usually **omits path compression** because find then only reads parent and creates no mutations to log. Combined with union by size, tree height stays O(log n), so find and union take O(log n) worst-case; snapshot takes O(1), and rolling back t records takes O(t).

The major value of this technique shines in multi-branch search or offline processing. For dynamic connectivity with a pre-known timeline, place each edge's active interval into a segment tree over time, DFS the tree, apply unions going down, and roll back coming up. That way, each query sees the exact set of edges active at its timestamp.

Remember three points: **rollback is LIFO**, **find usually does not compress paths**, and **rollback DSU is not an arbitrary online edge-deletion structure**. Choose it when a problem needs to backtrack between states or process known time intervals; if only merging groups in one direction, standard DSU is usually simpler and faster.
