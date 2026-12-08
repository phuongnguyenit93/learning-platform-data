# Binomial Heaps and Tree Merging by Degree

In the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, a binomial heap is a data structure designed to support efficient **merging of two priority queues**. Instead of storing all elements in a single tree, a binomial heap maintains a forest of trees with strictly defined shapes and degrees.

The central idea closely resembles binary addition:

- A binomial tree of degree `k` has exactly `2^k` nodes.
- Two binomial trees of the same degree can be linked into one tree of degree one higher.
- A valid binomial heap has at most one tree of each degree.
- The root list is ordered by increasing degree.

When melding two heaps, we merge the two root lists and link trees of matching degree. Each link acts like generating a carry bit in binary addition. Because there are only O(log n) root trees, melding completes in O(log n).

This lesson presents the construction of `B_k` trees, proves node counts and subtree structure, explains the min-heap and forest invariants, describes the meld algorithm including the three-trees-of-equal-degree case, and implements a binomial min-heap in Python. We also analyze priority queue operations, node ownership after melding, and common pitfalls.

## 1. Why Do We Need a Binomial Heap?

A **priority queue** stores elements with priorities. In a min-priority queue, the element with the smallest key is extracted first. Common operations include:

- `insert`: add an element.
- `find_min` or `peek_min`: inspect the smallest element.
- `extract_min`: retrieve and remove the smallest element.
- `meld` or `union`: merge two priority queues.
- `decrease_key`: decrease the key of an element with a handle.
- `delete`: remove an element.

A binary heap is usually stored in an array. It supports insert and extract-min in O(log n), yet merging two general binary heaps is inconvenient: the straightforward approach concatenates the data and re-heapifies, taking O(n+m).

A binomial heap fits when an application frequently needs to **meld two priority queues**. Examples:

- Merging two pending event sets.
- Combining job queues from two processors.
- Certain graph algorithm variants needing to meld priority structures.
- Divide-and-conquer algorithms that build sub-priority queues and merge them.

In return, a binomial heap uses more pointer links than an array-backed binary heap. It must manage a root list, child lists, parent pointers, and node degrees.

In the broader data-structure landscape, arrays and linked lists store elements by position or link; stacks and queues enforce LIFO/FIFO rules; hash tables support key lookups; trees represent hierarchical data; heaps prioritize extrema; graphs model general relationships. Binomial heaps combine heap ordering with mergeable forests of trees.

## 2. What Is a Binomial Tree?

A binomial tree of degree `k`, denoted `B_k`, is defined recursively:

- `B_0` consists of a single node.
- For `k > 0`, `B_k` is formed by linking two `B_{k-1}` trees: the root of one becomes a child of the root of the other.

We can visualize the structure from the definition:

~~~text
B0: a single root

B1: root with one B0 subtree

B2: root with two subtrees B1 and B0

B3: root with three subtrees B2, B1, and B0

B4: root with four subtrees B3, B2, B1, and B0
~~~

This diagram highlights the recursive subtree structure; it does not mean every node lies at the same depth.

### 2.1. Node Count of a Binomial Tree

Let `N(k)` be the number of nodes in `B_k`.

By definition:

\[
N(0)=1
\]

For `k > 0`, `B_k` consists of two `B_{k-1}` trees:

\[
N(k)=2N(k-1)
\]

Hence:

\[
N(k)=2^k
\]

Examples:

| Tree | Node Count |
|---|---:|
| `B_0` | 1 |
| `B_1` | 2 |
| `B_2` | 4 |
| `B_3` | 8 |
| `B_4` | 16 |
| `B_5` | 32 |

This is the most important property of a binomial heap: knowing a tree's degree tells you its exact node count.

### 2.2. Root Degree and Subtrees

The root of `B_k` has exactly `k` direct subtrees. Those subtrees are, in order:

\[
B_{k-1}, B_{k-2}, \ldots, B_1, B_0
\]

For instance, `B_3` has a root with three subtrees of degrees 2, 1, and 0:

~~~text
                 root (B3)
                /    |    \
              B2     B1    B0
~~~

The total node count also follows from the subtree structure:

\[
N(k)=1+\sum_{i=0}^{k-1}2^i
=1+(2^k-1)=2^k
\]

The root has degree `k`, where a **node's degree** here means its number of direct children, not its height and not its subtree node count.

### 2.3. Height of a Binomial Tree

Tree `B_k` has height `k` if height counts edges on the longest root-to-leaf path.

Thus:

- Node count is `2^k`.
- Height is `k`.
- Number of direct children of the root is `k`.

From `n=2^k`, we get `k=log_2 n`. Paths inside a binomial tree have length O(log n).

### 2.4. Linking Two Trees of the Same Degree

Suppose we have two min-binomial trees of the same degree `k`, with roots `x` and `y`.

- Compare the two root keys.
- The root with the smaller key remains the root.
- The other root is added as a child of the winning root.
- The winning root's degree increases from `k` to `k+1`.

~~~text
Before linking:                After linking:

       x                              x
      / \                           / | \
   B(k-1) ...                    B(k-1) ... y
                                      / \
                                  y's old subtrees
~~~

The entire tree rooted at `y` becomes a new subtree of `x`; the existing subtrees of both `x` and `y` remain intact.

Because each initial tree has `2^k` nodes, the new tree has:

\[
2^k+2^k=2^{k+1}
\]

Therefore, the new tree is indeed a `B_{k+1}`.

If both roots have equal keys, either can become the parent as long as the comparison rule is applied consistently. The code below uses `<=`, so on equality the first root wins.

## 3. Binomial Heap: An Ordered Forest of Trees

A binomial heap is a **forest** of binomial trees satisfying two sets of invariants.

### 3.1. Shape Invariant

1. Each tree in the forest is a binomial tree `B_k`.
2. Each degree appears at most once.
3. The root list is ordered by increasing degree.

If roots have degrees 0, 2, 4, the forest looks like:

~~~text
Root list by increasing degree:

  B0          B2                    B4
   o           o                     o
              / \                 subtrees
             B1  B0               B3, B2, B1, B0
~~~

A heap can lack trees of certain degrees. For example, a forest with `B_0` and `B_3` is valid; every degree from 0 to the maximum need not be present.

### 3.2. Min-Heap Order Invariant

Within each tree:

\[
key(parent)\le key(child)
\]

Thus the root of each tree is the smallest element in that tree. However, the smallest root across the **entire heap** must be found by comparing all roots in the forest.

Example:

~~~text
Root list by increasing degree:

   B0           B2                B3
    8            3                 5
                / \              /|\
               9  11            ...
~~~

The global minimum element is key 3, not necessarily the first root in the degree list.

If the root list has `r` trees, `find_min` by scanning the root list takes O(r). Since each degree appears at most once, `r=O(log n)`.

### 3.3. Connection to the Binary Representation of Node Count

Each tree `B_k` has `2^k` nodes. If a heap has one tree at each degree in a set `S`, the total node count is:

\[
n=\sum_{k\in S}2^k
\]

This is precisely the binary representation of `n`. Degree `k` having a tree corresponds to bit `k` being 1.

Example:

\[
13=8+4+1=2^3+2^2+2^0
\]

Thus a 13-node heap has the forest:

~~~text
B0 + B2 + B3
1  + 4  + 8  = 13
~~~

Similarly:

\[
22=16+4+2=2^4+2^2+2^1
\]

Its corresponding forest is `B_1`, `B_2`, and `B_4`.

The number of roots cannot exceed the number of bits in `n`:

\[
r\le \lfloor\log_2 n\rfloor+1
\]

This explains why melding binomial heaps completes in O(log n).

## 4. Merging Two Binomial Heaps

Merging two heaps `H_1` and `H_2` has two phases:

1. **Merge root lists:** combine two degree-sorted lists into one list sorted by degree.
2. **Consolidate:** traverse the merged list and link trees with matching degrees to restore the condition that each degree appears at most once.

Distinguish **merging lists** from **linking trees**. Merging only rearranges root links; linking makes one root a child of another and increments the parent tree's degree.

### 4.1. Phase 1: Merging Root Lists

Suppose:

~~~text
H1:  B0 → B2 → B4
H2:  B1 → B2 → B3
~~~

After merging in increasing degree order:

~~~text
B0 → B1 → B2 → B2 → B3 → B4
~~~

No trees have been linked yet. The list may contain two trees of the same degree; this is a valid intermediate state.

We can use the standard sorted linked-list merge:

- Compare the current root degrees of both lists.
- Append the root with the smaller degree to the result list.
- Advance the pointer of the chosen list.
- Repeat until one list ends; attach the remainder at the end.

If each heap has O(log n) roots, merging takes O(log n).

### 4.2. Phase 2: Linking Equal-Degree Trees

After merging, traverse the root list. When encountering two consecutive trees of the same degree `k`:

1. Compare both root keys.
2. Choose the root with the smaller key as parent.
3. Attach the other root as its child.
4. Increment the parent tree's degree to `k+1`.
5. Continue traversing so the new degree can be handled if it collides with the next tree.

Link function for min-heap:

~~~text
LINK(y, z):   # assumes degree(y) = degree(z)
    if key(y) < key(z):
        parent(z) = y
        sibling(z) = child(y)
        child(y) = z
        degree(y) = degree(y) + 1
    else:
        parent(y) = z
        sibling(y) = child(z)
        child(z) = y
        degree(z) = degree(z) + 1
~~~

In a representation using a singly linked child list, the new child root is prepended to the winning root's child list. This ordering leaves the direct children of a degree-`k` root in descending degree order `k-1, k-2, ..., 0`.

### 4.3. Why Must We Handle Three Consecutive Trees of Equal Degree?

This is a subtle detail that easily introduces bugs in consolidate.

Suppose the root list has three consecutive trees of the same degree:

~~~text
B_k → B_k → B_k
~~~

If we immediately link the first two trees, they produce `B_{k+1}`. The list would become:

~~~text
B_(k+1) → B_k
~~~

Ascending degree order would be broken.

The right approach is to **skip the first tree temporarily** and link the second tree with the third:

~~~text
Before:
B_k(a) → B_k(b) → B_k(c)

After linking b and c:
B_k(a) → B_(k+1)(winner)
~~~

The list remains ordered by increasing degree. If another degree `k+1` tree follows, the carry continues in the next iteration.

This condition is expressed in the standard algorithm:

- If `current`'s degree differs from `next`, advance.
- If `current`, `next`, and `next.sibling` all share the same degree, advance one step to defer linking.
- If only two consecutive trees share the same degree, link them.

### 4.4. Consolidate Pseudocode

~~~text
CONSOLIDATE(head):
    previous = None
    current = head

    while current.sibling != None:
        next = current.sibling

        if degree(current) != degree(next):
            previous = current
            current = next

        else if next.sibling != None
             and degree(next.sibling) == degree(current):
            # Three trees of equal degree; defer linking the first.
            previous = current
            current = next

        else if key(current) <= key(next):
            # current wins, next becomes a child of current.
            current.sibling = next.sibling
            LINK(next, current)

        else:
            # next wins, current becomes a child of next.
            if previous == None:
                head = next
            else:
                previous.sibling = next

            LINK(current, next)
            current = next

    return head
~~~

When `next` wins, `previous` remains the root preceding `current`; after linking `previous` to `next`, we continue inspecting `next`. Do not forget to update `head` when the very first root in the root list gets linked into the next root.

## 5. Merge Example as Binary Addition

Consider a first heap with 5 elements and a second heap with 3 elements.

Binary representations:

\[
5=4+1=2^2+2^0
\]

\[
3=2+1=2^1+2^0
\]

Thus:

~~~text
H1: B0 → B2
H2: B0 → B1
~~~

After merging root lists:

~~~text
B0 → B0 → B1 → B2
~~~

Begin consolidation:

**Step 1 — Link two B0 trees**

~~~text
B0 + B0 → B1
~~~

Root list becomes:

~~~text
B1 → B1 → B2
~~~

**Step 2 — Link two B1 trees**

~~~text
B1 + B1 → B2
~~~

Root list:

~~~text
B2 → B2
~~~

**Step 3 — Link two B2 trees**

~~~text
B2 + B2 → B3
~~~

Result:

~~~text
B3
~~~

Total nodes:

\[
5+3=8=2^3
\]

The resulting heap has a single `B_3` tree. The chain of links mirrors the carries when computing:

~~~text
  0101   (5)
+ 0011   (3)
------
  1000   (8)
~~~

Each pair of trees of the same degree creates one tree at the next degree, just as two 1 bits produce a carry bit.

### 5.1. When Three Trees Share the Same Degree

Suppose after merging we have:

~~~text
B0 → B1(a) → B1(b) → B1(c) → B3
~~~

Do not link `a` and `b` right away. The algorithm keeps `a`, links `b` and `c` into `B_2`, and the list becomes:

~~~text
B0 → B1(a) → B2(winner) → B3
~~~

If the new degree-2 root matched a following tree in another scenario, the loop would continue linking by the exact same rule. Deferring avoids creating a non-increasing degree list.

## 6. Node Representation in Python

A binomial heap node typically holds these fields:

| Field | Meaning |
|---|---|
| `key` | Priority key. |
| `value` | Payload associated with the key. |
| `degree` | Number of direct children of the node. |
| `parent` | Parent node, or `None` if root. |
| `child` | First child in the child list. |
| `sibling` | Next node in the sibling list or root list. |

Each tree uses a singly linked child list. The child list of a degree-`k` node is kept in descending degree order:

~~~text
parent (degree = 3)
  |
  child list:
  B2 → B1 → B0
~~~

The heap's root list is kept in ascending degree order. These two lists have opposite orders for different purposes:

- Root list ascends to merge two heaps.
- Child list descends so that when detaching a root's subtrees, reversing the list yields an ascending root list.

### 6.1. Node and Heap Class Implementation

The code below implements a **min-binomial heap**. `meld(other)` mutates both objects: the receiving heap takes all nodes, and the source heap becomes empty. This is a destructive meld, transferring node-structure ownership to the receiver.

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class BinomialNode:
    key: int
    value: object
    degree: int = 0
    parent: BinomialNode | None = None
    child: BinomialNode | None = None
    sibling: BinomialNode | None = None


class BinomialMinHeap:
    def __init__(self):
        self.head: BinomialNode | None = None
        self.size = 0

    @staticmethod
    def _merge_root_lists(
        first: BinomialNode | None,
        second: BinomialNode | None,
    ) -> BinomialNode | None:
        """Merge two root lists sorted by ascending degree."""
        dummy = BinomialNode(0, None)
        tail = dummy
        a, b = first, second

        while a is not None and b is not None:
            if a.degree <= b.degree:
                chosen = a
                a = a.sibling
            else:
                chosen = b
                b = b.sibling

            tail.sibling = chosen
            tail = chosen

        tail.sibling = a if a is not None else b
        return dummy.sibling

    @staticmethod
    def _link(
        child_root: BinomialNode,
        parent_root: BinomialNode,
    ) -> None:
        """Attach child_root as a child of parent_root."""
        child_root.parent = parent_root
        child_root.sibling = parent_root.child
        parent_root.child = child_root
        parent_root.degree += 1

    def _consolidate(self) -> None:
        """Restore invariant that each degree has at most one root."""
        if self.head is None:
            return

        previous = None
        current = self.head

        while current.sibling is not None:
            next_root = current.sibling

            # Two roots with different degrees: advance.
            if current.degree != next_root.degree:
                previous = current
                current = next_root
                continue

            # Three consecutive roots of equal degree: defer first root.
            if (
                next_root.sibling is not None
                and next_root.sibling.degree == current.degree
            ):
                previous = current
                current = next_root
                continue

            if current.key <= next_root.key:
                # current wins; unlink next_root from root list.
                current.sibling = next_root.sibling
                self._link(next_root, current)

            else:
                # next_root wins; replace current in root list.
                if previous is None:
                    self.head = next_root
                else:
                    previous.sibling = next_root

                self._link(current, next_root)
                current = next_root

    def meld(self, other: BinomialMinHeap) -> None:
        """Destructive meld: self receives nodes, other becomes empty."""
        if other is self:
            raise ValueError("Cannot meld a heap with itself")

        if other.head is None:
            return

        self.head = self._merge_root_lists(self.head, other.head)
        self._consolidate()

        self.size += other.size
        other.head = None
        other.size = 0

    def insert(self, key: int, value: object) -> BinomialNode:
        """Insert an element and return its node handle."""
        node = BinomialNode(key, value)

        singleton = BinomialMinHeap()
        singleton.head = node
        singleton.size = 1

        self.meld(singleton)
        return node

    def _minimum_root(self):
        if self.head is None:
            return None, None

        min_node = self.head
        min_previous = None
        previous = self.head
        current = self.head.sibling

        while current is not None:
            if current.key < min_node.key:
                min_node = current
                min_previous = previous

            previous = current
            current = current.sibling

        return min_node, min_previous

    def peek_min(self) -> tuple[int, object]:
        """Return smallest (key, value) without removing it."""
        min_node, _ = self._minimum_root()
        if min_node is None:
            raise IndexError("peek_min on empty heap")
        return min_node.key, min_node.value

    def extract_min(self) -> tuple[int, object]:
        """Retrieve and remove the root with the smallest key."""
        min_node, min_previous = self._minimum_root()

        if min_node is None:
            raise IndexError("extract_min on empty heap")

        # Detach min_node from root list.
        if min_previous is None:
            self.head = min_node.sibling
        else:
            min_previous.sibling = min_node.sibling

        # Child list has descending degrees; reverse into ascending root list.
        child = min_node.child
        reversed_children = None

        while child is not None:
            next_child = child.sibling
            child.parent = None
            child.sibling = reversed_children
            reversed_children = child
            child = next_child

        # Merge subtrees into root list and consolidate.
        self.head = self._merge_root_lists(
            self.head,
            reversed_children,
        )
        self._consolidate()

        result = (min_node.key, min_node.value)

        # Mark extracted node as detached.
        min_node.parent = None
        min_node.child = None
        min_node.sibling = None
        self.size -= 1

        return result

    def __len__(self) -> int:
        return self.size

    def is_empty(self) -> bool:
        return self.head is None
~~~

### 6.2. Why Reverse the Child List in extract_min?

Suppose the minimum root has degree 3. Its child list has descending degrees:

~~~text
B2 → B1 → B0
~~~

When removing the root, each subtree becomes an independent root tree. Because the heap's root list must be in ascending degree order, we reverse it:

~~~text
B0 → B1 → B2
~~~

Only then can we merge this list with the remaining root list. Without reversing, the root list would no longer be degree-sorted and consolidation steps would break.

### 6.3. Why Does insert Return a Node Handle?

`insert` returns the inserted node object. Callers can keep that handle to implement operations like `decrease_key` or `delete` in an extended version.

The current code does not provide `decrease_key`/`delete` by handle. If added, you must check that the node still belongs to the heap and handle promoting it up past parents. A common implementation swaps `(key, value)` payloads between the current node and its parent as the key decreases. When doing so, the handle still points to the same node object yet **is no longer bound to the same logical entry**. If the API requires handles to stay bound to logical entries, move the nodes themselves or add an indirection handle layer.

## 7. Checking Heap Invariants

After every meld or extract-min operation, verify:

1. The root list has strictly increasing degrees.
2. Every root has `parent is None`.
3. Every node has exactly `degree` subtrees.
4. Child lists have descending degrees from `degree - 1` down to 0.
5. Every child points back to the right parent.
6. Parent key is no greater than child key.
7. A degree-`k` tree has exactly `2^k` nodes.
8. Total node count equals `size`.

### 7.1. Validate Function

~~~python
def validate_heap(heap: BinomialMinHeap) -> bool:
    seen: set[BinomialNode] = set()

    def validate_tree(
        node: BinomialNode,
        expected_parent: BinomialNode | None,
    ) -> tuple[bool, int]:
        if node in seen:
            return False, 0
        seen.add(node)

        if node.parent is not expected_parent:
            return False, 0

        count = 1
        expected_degree = node.degree - 1
        child = node.child

        while child is not None:
            if child.degree != expected_degree:
                return False, 0
            if child.key < node.key:
                return False, 0

            ok, child_count = validate_tree(child, node)
            if not ok:
                return False, 0

            count += child_count
            expected_degree -= 1
            child = child.sibling

        if expected_degree != -1:
            return False, 0

        if count != (1 << node.degree):
            return False, 0

        return True, count

    total = 0
    previous_degree = -1
    root = heap.head

    while root is not None:
        if root.parent is not None:
            return False
        if root.degree <= previous_degree:
            return False

        ok, count = validate_tree(root, None)
        if not ok:
            return False

        total += count
        previous_degree = root.degree
        root = root.sibling

    return total == heap.size
~~~

The function uses `seen` to detect a node attached in multiple spots or cycles. Because `BinomialNode` declares `eq=False`, the set tracks nodes by object identity.

## 8. Testing Melding and Minimum Extraction

We create a 5-element heap and a 3-element heap. After melding, the receiving heap must have 8 elements and only a single degree-3 tree.

~~~python
left = BinomialMinHeap()
for key in [10, 40, 60, 70, 80]:
    left.insert(key, f"value-{key}")

right = BinomialMinHeap()
for key in [20, 30, 50]:
    right.insert(key, f"value-{key}")

assert len(left) == 5
assert len(right) == 3
assert validate_heap(left)
assert validate_heap(right)

left.meld(right)

assert len(left) == 8
assert len(right) == 0
assert right.is_empty()
assert validate_heap(left)
assert left.peek_min() == (10, "value-10")

extracted = [left.extract_min()[0] for _ in range(len(left))]

assert extracted == [10, 20, 30, 40, 50, 60, 70, 80]
assert left.is_empty()
assert validate_heap(left)
~~~

### 8.1. Testing Empty Heaps and Self-Meld

~~~python
empty = BinomialMinHeap()
nonempty = BinomialMinHeap()
nonempty.insert(7, "seven")

empty.meld(nonempty)
assert empty.peek_min() == (7, "seven")
assert nonempty.is_empty()
assert validate_heap(empty)
assert empty.extract_min() == (7, "seven")
assert empty.is_empty()
assert validate_heap(empty)

try:
    empty.peek_min()
except IndexError:
    pass
else:
    raise AssertionError("peek_min must raise when heap is empty")

try:
    empty.meld(empty)
except ValueError:
    pass
else:
    raise AssertionError("Cannot meld a heap with itself")
~~~

### 8.2. Testing Three Trees of Equal Degree

To test the deferring branch when three roots share the same degree, construct two heaps whose sizes cause a degree to appear three times after merging. This occurs when a carry from degree `k-1` meets two existing degree-`k` roots.

The `next_root.sibling.degree == current.degree` branch in `_consolidate` handles this by deferring the first root. We can verify the invariant across multiple consecutive melds:

~~~python
heaps = []
for start, count in [(0, 5), (100, 7), (200, 9), (300, 11)]:
    heap = BinomialMinHeap()
    for key in range(start, start + count):
        heap.insert(key, key)
    assert validate_heap(heap)
    heaps.append(heap)

combined = BinomialMinHeap()
for heap in heaps:
    combined.meld(heap)
    assert heap.is_empty()
    assert validate_heap(combined)

assert len(combined) == 32
assert combined.peek_min() == (0, 0)
~~~

The goal of testing is to confirm the root list stays strictly increasing by degree, subtrees have exact degrees, and each tree's size is a power of two after repeated melds.

## 9. Complexity Analysis

Let `n` be the total number of nodes in the heap. Because each degree has at most one tree, the number of roots is O(log n).

| Operation | Complexity in This Implementation | Explanation |
|---|---:|---|
| `insert` | O(log n) | Meld a single-node heap with current heap. |
| `meld` / `union` | O(log n) | Merge and consolidate at most O(log n) roots. |
| `peek_min` | O(log n) | Scan root list to find smallest key. |
| `extract_min` | O(log n) | Find min root, reverse up to O(log n) subtrees, then consolidate. |
| `decrease_key` | O(log n) | If added by walking from node up to root. |
| `delete` | O(log n) | If supported via decrease-key to negative infinity then extract-min. |
| Arbitrary key search | O(n) | No auxiliary index; may have to traverse entire forest. |
| Memory | O(n) | Each element is a node with links. |

Some implementations maintain an extra `min_root` pointer to make `peek_min` O(1). Then `insert` and `meld` must update the min pointer, and `extract_min` must locate the new min after modifying the root list. The code in this lesson does not cache `min_root`, so `peek_min` is O(log n).

### 9.1. Why Is meld O(log n)?

Each heap has at most:

\[
\lfloor\log_2 n\rfloor+1
\]

roots. If two heaps have `n_1` and `n_2` nodes, the input root count is O(log n_1 + log n_2), which is O(log(n_1+n_2)).

Merging two lists takes time linear in root count. Consolidate also traverses a number of roots linear in list length and performs at most O(log(n_1+n_2)) links, because the result has at most one root per degree.

Thus:

\[
T_{meld}=O(\log(n_1+n_2))
\]

### 9.2. Why Is extract-min O(log n)?

The minimum root sits in a list of O(log n) roots, so locating it takes O(log n). A degree-`k` root has `k` children, with `k≤log_2 n`. Reversing the child list takes O(log n), then merging and consolidating with remaining roots also takes O(log n).

Thus the entire extract-min takes O(log n).

### 9.3. Trade-Offs Against Binary Heaps

| Criterion | Binary heap | Binomial heap |
|---|---|---|
| Storage | Contiguous array | Forest of linked trees |
| `peek_min` | O(1) | O(log n) if scanning roots; O(1) if caching min pointer |
| `insert` | O(log n) | O(log n) worst-case in this code |
| `extract_min` | O(log n) | O(log n) |
| `meld` two heaps | Typically O(n+m) if re-heapifying | O(log(n+m)) |
| Pointer overhead | Low | More pointers |
| Memory locality | Good | Often poorer due to per-node allocations |

If a workload is mainly push/pop and needs locality, an array-backed binary heap is usually the simple choice. If melding is frequent and important, a binomial heap is worth considering.

## 10. Destructive Meld and Node Ownership

Merging two heaps can follow two contracts.

### 10.1. Destructive Meld

The receiving heap takes all nodes from the source heap. Afterward:

- The receiving heap holds the total element count.
- The source heap becomes empty.
- No nodes are copied.
- Node identities stay unchanged; only links change.

This is the contract of the `meld` method in the Python code.

If both heaps continued pointing to the root list after melding, they would share ownership of one structure. An insert or extract-min through one heap could corrupt the other. Hence you must **clear the root pointer and reset size to 0 on the source heap** after transferring ownership.

### 10.2. Non-Destructive Meld

Another API can create a new heap while keeping both source heaps usable. The straightforward way copies all trees/nodes and merges the copies, taking O(n+m) time and space.

Persistent structures can share immutable nodes, but require dedicated design; mutable nodes with parent/child/sibling pointers cannot be shared arbitrarily.

### 10.3. Node Handles After Meld

If a caller holds a direct reference to a node before melding:

- The node object still exists.
- The node's identity is unchanged.
- The node now belongs to the receiving heap after melding.
- The API must specify which heap a handle may be used with.

In the sample code, `BinomialNode` stores no owner pointer, so it cannot self-verify heap membership. A production library can add owner/generation handles or track membership through a node-management layer.

## 11. Common Mistakes

1. **Thinking a degree-`k` tree has `k` nodes.** It actually has `2^k` nodes.
2. **Confusing degree with height.** The root of `B_k` has degree `k` and tree height `k`, yet other nodes have smaller degrees.
3. **Allowing two roots of the same degree after consolidation.** A heap must have at most one root per degree.
4. **Failing to keep the root list sorted by degree.** Merging two lists and consolidating rely on this ordering.
5. **Linking two trees of different degrees.** Only equal-degree trees may link to yield a binomial tree of the next degree.
6. **Making the root with the larger key the parent in a min-heap.** That breaks heap-order.
7. **Forgetting to increment the winning root's degree.** Degree must match direct child count.
8. **Not updating the losing root's parent pointer.** Walking up to parents and handle operations will break.
9. **Overwriting `sibling` before detaching a root from the root list.** Can lose the rest of the list.
10. **Immediately linking the first two when three roots share a degree.** Can produce a descending-degree root list; defer per the three-tree rule.
11. **Forgetting to update `head` when the first root is linked into the next root.** The heap can lose the new root.
12. **Not reversing the child list during `extract_min`.** The merged root list would no longer ascend by degree.
13. **Not clearing `parent` to `None` on subtrees detached from the min root.** Nodes would still point to a removed parent.
14. **Forgetting to decrement `size` on `extract_min`.** The size counter would disagree with node count.
15. **Leaving root pointers intact on the source heap after destructive meld.** Two heaps would mutate the same mutable structure.
16. **Assuming arbitrary key search is O(log n).** Without a secondary key index, general search can take O(n).
17. **Assuming `peek_min` is always O(1).** Only true if the implementation stores and maintains a min-root pointer.
18. **Treating node handles as entry handles after payload swaps.** A node object keeps its identity while logical key/value pairs moved to another node.

## 12. Self-Check

**Question 1.** How many nodes does binomial tree `B_0` have?

**Answer:** One node.

**Question 2.** How many nodes does tree `B_k` have?

**Answer:** `2^k` nodes, because `B_k` is formed from two `B_{k-1}` trees.

**Question 3.** How many direct subtrees does the root of `B_k` have?

**Answer:** `k` subtrees, namely `B_{k-1}, B_{k-2}, ..., B_0`.

**Question 4.** Can a binomial heap contain two trees of the same degree after consolidation?

**Answer:** No. Each degree has at most one root tree.

**Question 5.** Why is the number of roots in an `n`-node heap O(log n)?

**Answer:** Each root represents a distinct power of two in the binary representation of `n`.

**Question 6.** What tree results from linking two `B_k` trees?

**Answer:** Tree `B_{k+1}`, with `2^{k+1}` nodes.

**Question 7.** In a min-binomial heap, which root becomes the parent when linking?

**Answer:** The root whose key is less than or equal to the other root's key.

**Question 8.** Why must the root list be sorted by increasing degree?

**Answer:** To merge two root lists in O(log n) and consolidate by handling adjacent equal-degree trees.

**Question 9.** Why must consolidate defer when three consecutive roots have the same degree?

**Answer:** Linking the first two roots can place a higher-degree tree before a lower-degree tree, breaking root-list order. Linking the second and third preserves ascending order.

**Question 10.** Why must the child list be reversed during `extract_min`?

**Answer:** Child lists have descending degrees; reversing puts those subtrees into the root list in ascending degree order.

**Question 11.** How does a destructive meld affect the source heap?

**Answer:** The source heap becomes empty with size 0 because node ownership transfers to the receiving heap.

**Question 12.** What is the complexity of `peek_min` in an implementation that does not cache a min pointer?

**Answer:** O(log n), because it scans up to O(log n) roots.

**Question 13.** Is searching for an arbitrary key in a binomial heap guaranteed to be O(log n)?

**Answer:** No. Without an auxiliary index, up to O(n) nodes may have to be traversed.

**Question 14.** When melding two heaps with 5 and 3 nodes respectively, what shape does the resulting forest have?

**Answer:** One `B_3` tree with 8 nodes, because `5+3=8=2^3`.

## Key Takeaways

- Binomial tree `B_k` has exactly `2^k` nodes, root degree `k`, and subtrees `B_{k-1}, ..., B_0`.
- A binomial heap is a forest of binomial trees; the root list ascends by degree and each degree appears at most once.
- Linking two equal-degree trees: the root with the smaller key becomes parent, the other becomes a child, and the parent's degree increments by one.
- Melding has two steps: merge degree-sorted root lists, then consolidate equal-degree trees.
- When three consecutive trees share the same degree, defer linking the first tree to preserve ascending root-list order.
- Extract-min removes the minimum root, reverses its child list from descending to ascending degrees, then merges and consolidates.
- With `n` nodes, the root count is O(log n); meld and extract-min take O(log n). In this implementation, peek-min is also O(log n) because it scans the root list.
- Destructive meld transfers node ownership to the receiving heap and empties the source heap; handle and ownership semantics must be documented clearly.
