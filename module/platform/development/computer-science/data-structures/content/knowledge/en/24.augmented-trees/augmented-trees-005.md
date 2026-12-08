# Interval Trees and Detecting Intersecting Intervals

An **interval tree** is a data structure used to store intervals and find those that intersect a query interval. It appears in scheduling, resource management, collision detection, memory region analysis, active session history, and geometric problems.

A common dynamic implementation uses a balanced binary search tree, sorting nodes by the left endpoint of the interval and **augmenting** each node with a max_high value: the largest right endpoint in the entire subtree. This extra information allows skipping an entire subtree if every interval in it ends before the query interval.

This lesson focuses on an interval search tree using an AVL tree and max_high. We will define intersection, build the tree invariants, find one interval or list multiple intersecting intervals, update after insert/delete/rotation, and analyze costs. At the end of the lesson, Python code illustrates an AVL tree storing intervals.

After this lesson, you will be able to:

1. Determine whether two intervals intersect under a chosen endpoint convention.
2. Explain why sorting by left endpoint alone is insufficient for efficient intersection queries.
3. Maintain max_high for every subtree.
4. Find an intersecting interval in O(log n) on a balanced tree.
5. List all intersecting intervals by pruning subtrees.
6. Update metadata on insertion, deletion, and AVL rotation.
7. Distinguish an augmented interval tree from a centered interval tree and a segment tree.

## 1. Intervals and the intersection condition

A closed interval is represented as:

\[
I=[low,high],\qquad low\le high.
\]

low is the left endpoint, high is the right endpoint. In this lesson, two intervals are considered to intersect if they share at least one point, including endpoint points.

Given:

\[
A=[a_l,a_h],\qquad B=[b_l,b_h].
\]

Two intervals intersect if and only if:

\[
a_l\le b_h\quad\text{and}\quad b_l\le a_h.
\]

Equivalently, they do not intersect if one interval lies completely to the left of the other:

\[
a_h<b_l\quad\text{or}\quad b_h<a_l.
\]

Example:

~~~text
A = [2, 6]
B = [5, 9]

2 ----- 5 ----- 6 ----- 9
|------ A ------|
        |------ B ------|

Intersection: [5, 6]
~~~

The two intervals [2,6] and [5,9] intersect because 5 ≤ 6 and 2 ≤ 9.

### Boundary cases

With closed intervals:

- [1,4] and [4,7] intersect at point 4.
- [1,4] and [5,7] do not intersect.
- [3,3] is a valid interval containing just point 3.
- [3,3] intersects [2,3] and [3,8].

If an application uses half-open intervals [low, high), the intersection condition changes to:

\[
a_l<b_h\quad\text{and}\quad b_l<a_h.
\]

Then [1,4) and [4,7) do not intersect; the interval [3,3) is empty. Never mix closed and half-open interval comparison conditions in the same index.

Therefore, pruning conditions must also change consistently: for half-open intervals, a subtree can be skipped when max_high <= query.low and the node/right subtree can be skipped when node.low >= query.high. The rest of this lesson uses closed intervals and the corresponding strict/non-strict comparisons.

## 2. The interval intersection detection problem

Suppose we store n intervals:

\[
S=\{I_1,I_2,\ldots,I_n\}.
\]

A query provides an interval Q and asks for:

1. **Any-overlap query:** is there at least one interval intersecting Q? If so, return one interval.
2. **All-overlaps query:** return all intervals intersecting Q.
3. **Point-stabbing query:** which intervals contain point x? This is a special case of an intersection query with [x,x] when using closed intervals.

If scanning the entire list, each query costs O(n). With many queries, we want to skip groups of intervals guaranteed not to intersect Q.

### Why is sorting by left endpoint alone not enough?

Sorting by low tells us where intervals start, but does not tell us how far an interval in a subtree might extend.

Example:

| Interval | low | high |
| --- | ---: | ---: |
| A | 1 | 2 |
| B | 3 | 100 |
| C | 4 | 5 |
| D | 6 | 8 |

If querying [50,60], interval B intersects the query even though it starts at 3. Looking only at the low of a subtree is not enough to decide to skip that subtree. We need to know the largest right endpoint a subtree can reach.

## 3. Augmenting a search tree with max_high

We store intervals in a balanced binary search tree, usually an AVL tree or red-black tree. Nodes are ordered by key:

\[
key(I)=(I.low,\ I.high,\ I.id).
\]

low is the primary sorting component. high and id distinguish intervals sharing the same left endpoint; ID enables storing multiple identical intervals.

Each node stores:

- low: left endpoint of the interval.
- high: right endpoint of the interval.
- id: interval identifier.
- left, right: two subtrees.
- height or tree balancing metadata.
- max_high: largest right endpoint in the subtree rooted at that node.

Augmentation invariant:

\[
max\_high(x)=
\max\bigl(
x.high,\ max\_high(x.left),\ max\_high(x.right)
\bigr).
\]

If a subtree is empty, omit the corresponding term from max.

Example:

~~~text
                  [8, 12]
                  max=30
                 /      \
          [3, 30]         [14, 18]
          max=30          max=25
               \              \
              [5, 9]          [20, 25]
              max=9           max=25
~~~

At the root, max_high=30 because interval [3,30] has the largest right endpoint. The right subtree has max_high=25, meaning no interval in that subtree ends after 25.

### Search invariant and augmentation invariant

The tree must simultaneously maintain two sets of conditions:

1. **BST ordering:** every key in the left subtree is smaller than the node's key; every key in the right subtree is larger than the node's key.
2. **Augmentation:** max_high equals the largest right endpoint of the node itself and its two subtrees.

BST ordering bounds intervals by low; max_high enables pruning by high. Both must be valid for queries to work.

## 4. Why does max_high enable pruning?

Given a closed query interval:

\[
Q=[q_l,q_h].
\]

If a subtree has:

\[
max\_high<q_l,
\]

then every interval in the subtree ends before Q's left endpoint. No interval can intersect Q, so we skip the entire subtree.

This is the most important pruning rule:

~~~text
If subtree.max_high < query.low:
    skip subtree
~~~

Conversely, max_high >= q_l only says that at least one interval in the subtree extends far enough. It does not guarantee that this interval starts before or at q_h. We still need to check low and the specific interval.

### Example

Query Q=[10,15].

- Subtree A has max_high=8: skip, because all intervals end before 10.
- Subtree B has max_high=12: cannot skip yet; there could be an interval [7,12] intersecting Q.
- A node with low=18: the node itself and every node to its right start after 15, so none can intersect Q.

max_high prunes by the right endpoint; BST ordering prunes by the left endpoint.

## 5. Finding an intersecting interval

With a BST augmented by max_high, we can find an interval intersecting Q starting from the root:

~~~text
find_any_overlap(node, Q):
    while node exists:
        if node.interval overlaps Q:
            return node.interval

        if node.left exists
           and node.left.max_high >= Q.low:
            node = node.left
        else:
            node = node.right

    return not found
~~~

For closed intervals, overlap check:

\[
node.low\le q_h\quad\text{and}\quad q_l\le node.high.
\]

### Intuition behind branch selection

If the left subtree has max_high < q_l, all intervals in the left subtree end too early. We know for certain there is no answer on the left, so we go right.

If the left subtree has max_high >= q_l, the left subtree can still contain an answer; we prioritize going left. Because keys are ordered by low, if the current node already starts after q_h, the right subtree definitely has no answer.

Correctness of branch selection can be verified in two cases when the current node does not overlap Q:

- If node.low > q_h, the current node and the entire right subtree start too late. Only the left subtree can still contain an answer.
- If node.low <= q_h, since the current node does not overlap Q, we must have node.high < q_l. If left.max_high < q_l, all intervals on the left end too early, so we must go right. If left.max_high >= q_l, an interval achieving that right endpoint lies on the left, so it has low <= node.low <= q_h and high >= q_l; it overlaps Q, so going left does not miss an answer.

In the first case, if the left subtree also has max_high < q_l, then neither subtree can overlap Q; going right will eventually terminate without finding an interval.

### Cost

If the tree is balanced, height is O(log n). Each step only checks the current interval and descends one branch:

\[
T_{\text{any overlap}}=O(\log n).
\]

This is the query for finding **one** intersecting interval. Do not infer that listing all intersecting intervals is also always O(log n).

## 6. Listing all intersecting intervals

To return all intervals intersecting Q, we traverse recursively with pruning:

~~~text
report(node, Q):
    if node is empty or node.max_high < Q.low:
        return

    report(node.left, Q)

    if node.low > Q.high:
        return

    if node.interval overlaps Q:
        output node.interval

    report(node.right, Q)
~~~

Two pruning rules:

1. node.max_high < Q.low: the entire subtree ends too early.
2. node.low > Q.high: the current node and the entire right subtree start too late; only the left subtree can still contain answers.

### Example

Interval set:

\[
\{[1,4],[3,8],[6,10],[12,15],[18,22]\}.
\]

Query:

\[
Q=[7,13].
\]

Results:

- [3,8] intersects Q at [7,8].
- [6,10] intersects Q at [7,10].
- [12,15] intersects Q at [12,13].
- [1,4] and [18,22] do not intersect.

Returned results can be visited in ascending low order if we traverse left, node, right.

### Listing cost

With an AVL tree, each skipped subtree is pruned in O(1) at its root. This simple traversal has a conservative bound of:

\[
O(\min(n,(k+1)\log n)),
\]

where k is the number of returned intervals. This bound reflects the paths in the tree to the results and the pruned boundary branches. When k is large, at least O(k) cost to output k results is unavoidable.

Intuition for the bound: each visited node lies either on a path to a reported interval or on the path locating the boundary where low exceeds query.high. AVL has height O(log n), so the union of k paths to results and the boundary path has at most O((k+1)log n) nodes; the total node count also never exceeds n.

The recursion stack of this traversal has depth O(log n) thanks to AVL; the result list requires O(k) memory. If only checking whether any result exists, using the any-overlap query is more economical and takes O(log n) time.

There are specialized interval tree structures, such as static centered interval trees, that support reporting k results in O(log n+k) under the appropriate model and storage layout. Do not assign that O(log n+k) bound to every augmented BST merely because it has a max_high field.

## 7. Inserting an interval

When inserting interval I=[low,high]:

1. Check low <= high.
2. Use key (low, high, id) to find the position in the BST.
3. Create a new node at the leaf position.
4. Walk back up to ancestors, updating height and max_high.
5. If using AVL, rebalance the tree via rotations when needed.

After updating a node x:

\[
max\_high(x)=
\max(x.high,\ max\_high(x.left),\ max\_high(x.right)).
\]

If the tree is AVL, the path from the new node to the root has O(log n) nodes. Each recomputation of max_high takes O(1), and each rotation also updates metadata in O(1). Therefore:

\[
T_{\text{insert}}=O(\log n).
\]

If given a static set of intervals upfront, we can sort them by key and build a balanced tree from the middle of the array in O(n) after the O(n log n) sort; when building bottom-up, compute height and max_high right after creating the two subtrees.

### Inserting duplicate intervals

Two intervals can share the same low and high. If the application needs to keep every record, attach a distinct ID and use the ID as a key tie-breaker. If only a set of non-duplicate intervals is needed, clearly define how inserting an already-existing interval is handled.

## 8. Deleting an interval

Delete by BST key (low, high, id):

1. Locate the exact node to delete.
2. Perform BST deletion: leaf node, one-child node, or two-child node.
3. For a two-child node, replace with the successor/predecessor according to BST rules.
4. Update height and max_high on the way back up.
5. Rebalance AVL if needed.

Important point: deleting an interval with the largest right endpoint in a subtree can cause max_high to decrease. Therefore, you cannot simply decrement the old value by a fixed formula; it must be recomputed from the node's interval and the metadata of its two subtrees.

With an AVL tree, the search and update path has O(log n) nodes:

\[
T_{\text{delete}}=O(\log n).
\]

If no ID or sufficiently distinguishing key is stored, deletion might remove the wrong copy among multiple identical intervals.

## 9. Maintaining max_high during tree rotations

AVL rotations change subtree structure. After a rotation, max_high at affected nodes must be recomputed according to the new structure.

Example right rotation:

~~~text
        y                       x
       / \                     / \
      x   C       -->         A   y
     / \                         / \
    A   B                       B   C
~~~

Update order:

1. Rewire the pointers.
2. Recompute y's metadata (the node moving down).
3. Recompute x's metadata (the node moving up).

For each node:

\[
max\_high=\max(high,\ left.max\_high,\ right.max\_high).
\]

Left rotation is symmetric. If x is updated before y, x may read stale metadata from subtree y and store an incorrect value.

### Why is updating only along the search path sufficient?

Insert/delete modifies only a single branch from the edit site to the root. Subtrees not on this path keep their contents unchanged, so their max_high does not change. Each ancestor along the path is recomputed from its own value and its two subtrees; after each rotation, structurally altered nodes are recomputed immediately.

## 10. Summary of complexity

Assume an AVL tree where each node stores one interval and max_high:

| Operation | Complexity |
| --- | --- |
| Find one intersecting interval | O(log n) |
| Insert an interval | O(log n) |
| Delete an interval by key | O(log n) |
| Point query x | O(log n) to find one interval containing x |
| List all k intersecting intervals via pruning | O(min(n,(k+1) log n)) with simple traversal |
| Traverse all intervals in order | O(n) |
| Memory | O(n) |

If AVL is replaced with an unbalanced BST, height h can grow up to n:

- Search any overlap: O(h), worst-case O(n).
- Insert/delete: O(h), worst-case O(n).
- Reporting queries can also end up visiting O(n) nodes.

max_high does not balance the tree on its own. To maintain O(log n) for updates and single-result queries, augmentation must be combined with a balanced tree like AVL or a red-black tree.

## 11. Python implementation: AVL interval tree

The following example uses closed intervals, comparable endpoints, and comparable IDs. The key (low, high, interval_id) allows storing intervals with identical endpoints as long as their IDs differ. The tree maintains both height and max_high.

~~~python
class IntervalNode:
    def __init__(self, low, high, interval_id):
        self.low = low
        self.high = high
        self.interval_id = interval_id
        self.left = None
        self.right = None
        self.height = 1
        self.max_high = high

    @property
    def key(self):
        return (self.low, self.high, self.interval_id)


class IntervalTree:
    def __init__(self):
        self.root = None
        self.size = 0

    @staticmethod
    def _height(node):
        return node.height if node is not None else 0

    def _refresh(self, node):
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )

        maximum = node.high
        if node.left is not None:
            maximum = max(maximum, node.left.max_high)
        if node.right is not None:
            maximum = max(maximum, node.right.max_high)
        node.max_high = maximum

    def _balance_factor(self, node):
        return (
            self._height(node.left)
            - self._height(node.right)
        )

    def _rotate_right(self, old_root):
        new_root = old_root.left
        middle = new_root.right

        new_root.right = old_root
        old_root.left = middle

        self._refresh(old_root)
        self._refresh(new_root)
        return new_root

    def _rotate_left(self, old_root):
        new_root = old_root.right
        middle = new_root.left

        new_root.left = old_root
        old_root.right = middle

        self._refresh(old_root)
        self._refresh(new_root)
        return new_root

    def _rebalance(self, node):
        if node is None:
            return None

        self._refresh(node)
        balance = self._balance_factor(node)

        if balance > 1:
            if self._balance_factor(node.left) < 0:
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)

        if balance < -1:
            if self._balance_factor(node.right) > 0:
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)

        return node

    def insert(self, low, high, interval_id):
        if low > high:
            raise ValueError("low must be less than or equal to high")

        key = (low, high, interval_id)

        def add(node):
            if node is None:
                return IntervalNode(low, high, interval_id)

            if key < node.key:
                node.left = add(node.left)
            elif key > node.key:
                node.right = add(node.right)
            else:
                raise ValueError("interval with the same key already exists")

            return self._rebalance(node)

        self.root = add(self.root)
        self.size += 1

    @staticmethod
    def _overlaps(node, query_low, query_high):
        return (
            node.low <= query_high
            and query_low <= node.high
        )

    def find_any_overlap(self, query_low, query_high):
        if query_low > query_high:
            raise ValueError("query_low must be <= query_high")

        node = self.root
        while node is not None:
            if self._overlaps(node, query_low, query_high):
                return (node.low, node.high, node.interval_id)

            if (
                node.left is not None
                and node.left.max_high >= query_low
            ):
                node = node.left
            else:
                node = node.right

        return None

    def all_overlaps(self, query_low, query_high):
        if query_low > query_high:
            raise ValueError("query_low must be <= query_high")

        result = []

        def visit(node):
            if node is None or node.max_high < query_low:
                return

            visit(node.left)

            # Every key in the right subtree has low >= node.low.
            if node.low > query_high:
                return

            if self._overlaps(node, query_low, query_high):
                result.append(
                    (node.low, node.high, node.interval_id)
                )

            visit(node.right)

        visit(self.root)
        return result

    @staticmethod
    def _minimum(node):
        while node.left is not None:
            node = node.left
        return node

    def delete(self, low, high, interval_id):
        key = (low, high, interval_id)

        def remove_key(node, target_key):
            if node is None:
                return None, False

            if target_key < node.key:
                node.left, removed = remove_key(
                    node.left, target_key
                )
            elif target_key > node.key:
                node.right, removed = remove_key(
                    node.right, target_key
                )
            else:
                if node.left is None:
                    return node.right, True
                if node.right is None:
                    return node.left, True

                successor = self._minimum(node.right)
                successor_key = successor.key
                node.low = successor.low
                node.high = successor.high
                node.interval_id = successor.interval_id
                node.right, _ = remove_key(
                    node.right, successor_key
                )
                removed = True

            if not removed:
                return node, False
            return self._rebalance(node), True

        self.root, removed = remove_key(self.root, key)
        if removed:
            self.size -= 1
        return removed

    def __iter__(self):
        def walk(node):
            if node is None:
                return
            yield from walk(node.left)
            yield (node.low, node.high, node.interval_id)
            yield from walk(node.right)

        return walk(self.root)


tree = IntervalTree()
for interval_id, (low, high) in enumerate([
    (1, 4),
    (3, 8),
    (6, 10),
    (12, 15),
    (18, 22),
]):
    tree.insert(low, high, interval_id)

assert tree.find_any_overlap(7, 13) is not None
assert tree.all_overlaps(7, 13) == [
    (3, 8, 1),
    (6, 10, 2),
    (12, 15, 3),
]

assert tree.delete(6, 10, 2)
assert not tree.delete(6, 10, 2)
assert tree.all_overlaps(7, 13) == [
    (3, 8, 1),
    (12, 15, 3),
]
~~~

### How to read the code

- height maintains AVL balance; max_high maintains the largest right endpoint.
- _refresh() updates both metadata fields from the node and its two subtrees.
- Each rotation calls _refresh() for the downward node first, then the upward node.
- find_any_overlap() follows only one branch, using left.max_high to decide whether the left subtree can be skipped.
- all_overlaps() traverses with pruning and returns results in key order.
- delete() removes the exact key (low, high, id) and recomputes metadata on the way back up.
- The example allows multiple intervals with identical endpoints if their IDs differ; exact duplicate keys are rejected.

The sample code assumes endpoints and IDs have a consistent comparison order. In a real application, the ID type, interval duplicate policy, and endpoint handling should be defined from the outset.

## 12. Validating tree invariants

When debugging an interval tree, you must check BST structure, AVL balance, and augmentation.

For each node x:

1. Every key in the left subtree is smaller than x.key.
2. Every key in the right subtree is larger than x.key.
3. height(x) = 1 + max(height(left), height(right)).
4. abs(height(left) - height(right)) <= 1.
5. max_high(x) = max(x.high, left.max_high, right.max_high) with empty subtrees omitted.
6. The counted number of nodes equals size.

If BST ordering is valid but max_high is wrong, queries may skip subtrees containing results. If max_high is valid but BST ordering is broken, the low-based pruning rule may discard the wrong branch.

### A manual check

Suppose a subtree has the intervals:

\[
[2,5],\ [4,20],\ [7,9].
\]

The largest right endpoint is 20, so the subtree root's max_high must equal 20. If [4,20] is deleted, the new value must be 9, not kept as 20.

## 13. Interval trees and related structures

The name “interval tree” is used for several distinct variants. Choose the right variant for the workload.

| Structure | Organization | Suitable use cases |
| --- | --- | --- |
| Augmented interval search tree | Balanced BST by low, each node stores max_high | Dynamic insert/delete and finding an intersecting interval |
| Centered interval tree | Choose center, store center-crossing intervals and recurse on both sides | Static interval sets, reporting intersecting intervals |
| Segment tree | Decompose coordinate domain into canonical segments | Point/range queries and aggregates or domain-based interval storage |
| Interval skip list | Multi-level list with interval storage structures | Certain dynamic workloads needing good expected bounds |
| Scanning a sorted list | Sort by low then filter | Small data or infrequent queries |

### Interval tree is not synonymous with segment tree

An augmented interval tree stores each interval at a single node and uses max_high to prune the search tree. A segment tree decomposes the coordinate domain; a single interval may be mapped to multiple canonical tree nodes. Both structures solve related problems, but their storage, memory, and query costs differ.

### When fast reporting of many results is needed

If the application primarily runs all-overlaps queries on static data, a centered interval tree may be more suitable. If frequent inserts/deletes are needed, an augmented balanced BST is usually more convenient. If discrete-coordinate queries or range aggregates are needed, a segment tree may be the right choice.

## 14. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Sorting only by low without storing max_high | Must scan many nodes to know if a subtree can overlap | Maintain max_high for every subtree |
| Updating max_high on insert but forgetting delete | Stale values too large or small cause wrong pruning | Recompute from node and two subtrees after every change |
| Rotating tree without refreshing metadata | Tree may pass BST/AVL checks yet interval queries fail | Refresh downward node first, upward node second |
| Using wrong endpoint conditions | Misses endpoint overlaps or reports false overlaps | Fix closed/half-open semantics |
| Assuming max_high >= query.low suffices for overlap | An interval might start after query.high | Check both low and high of the interval |
| Confusing finding one interval with listing all | Gives wrong O(log n) bound for all results | Analyze any-overlap and all-overlaps separately |
| Claiming O(log n) for an unbalanced BST | Tree can degenerate into a list | Use AVL/red-black tree if O(log n) is needed |
| Not using an ID when intervals overlap identically | Cannot distinguish records on deletion | Use a key with a unique ID component |
| Using max_high as a substitute for tree balancing | Paths can still be O(n) long | Augmentation and balancing solve two separate problems |
| Confusing interval trees with segment trees | Choosing wrong storage layout and complexity | Identify whether query is overlap, point-stabbing, or range aggregate |

## 15. Self-check exercises

### Exercise 1 — Checking intersection

Do the two closed intervals [2,6] and [6,9] intersect?

**Answer:** Yes. They intersect at point 6.

### Exercise 2 — Non-intersecting intervals

Do [1,3] and [4,8] intersect? Which condition shows this?

**Answer:** No. The first interval ends before the second starts: 3 < 4.

### Exercise 3 — Overlap condition

Write the condition for two closed intervals [a_l,a_h] and [b_l,b_h] to intersect.

**Answer:** \(a_l\le b_h\) and \(b_l\le a_h\).

### Exercise 4 — Computing max_high

A subtree contains [1,5], [3,12], [8,10]. What is the subtree's max_high?

**Answer:** 12.

### Exercise 5 — Subtree pruning

Query Q=[10,15]. A subtree has max_high=7. Do we need to traverse that subtree?

**Answer:** No. Every interval in the subtree ends before 10 and thus cannot intersect Q.

### Exercise 6 — Limitation of max_high

Query Q=[10,15], subtree has max_high=20. Can we conclude with certainty that an intersecting interval exists?

**Answer:** No. The interval reaching high=20 could start after 15. max_high only tells us the subtree cannot yet be eliminated by its right endpoint.

### Exercise 7 — Inserting an interval

When inserting [4,18] into the tree, an ancestor had max_high=12 and its two subtrees have maxes 18 and 9 respectively. What is the new value of max_high at the ancestor?

**Answer:** 18, the maximum of the node's high and the max_high of both subtrees.

### Exercise 8 — Deleting the largest interval

A subtree has max_high=100 caused by interval [20,100]. After deleting that interval, can max_high=100 be kept?

**Answer:** No, it must be recomputed from the node and its two subtrees. If no remaining interval ends at 100, max_high must decrease.

### Exercise 9 — Rotation update

After a right rotation, which node's metadata should be refreshed first?

**Answer:** The downward node first, then the upward node, because the upward node depends on the newly updated metadata of the changed subtree.

### Exercise 10 — Complexity

For an AVL interval tree with n intervals, how much time does finding one intersecting interval take?

**Answer:** O(log n), because each step descends one branch and AVL height is O(log n).

### Exercise 11 — All-overlaps

If a query returns k intersecting intervals, can we always claim the simple augmented BST traversal takes O(log n+k)?

**Answer:** No. Simple max_high traversal has a conservative bound of O(min(n,(k+1)log n)); specialized centered interval tree structures can achieve O(log n+k).

### Exercise 12 — Choosing a structure

An application performs many interval inserts/deletes and frequently asks for any interval intersecting Q. Which structure is appropriate?

**Answer:** An augmented balanced interval search tree, such as AVL with max_high, because updates and single-overlap queries are both O(log n).

---

**Key takeaway:** With closed intervals, two intervals [a_l,a_h] and [b_l,b_h] intersect when \(a_l\le b_h\) and \(b_l\le a_h\). An augmented interval tree sorts by low and stores max_high for every subtree; if max_high < query.low, the entire subtree can be skipped. Combined with an AVL or red-black tree, finding one intersecting interval, inserting, and deleting take O(log n). When listing all results, traversal cost must be accounted for; the simple augmented BST approach has a conservative bound of O(min(n,(k+1)log n)). Always update max_high after insertion, deletion, and rotation, and clearly establish endpoint conventions.
