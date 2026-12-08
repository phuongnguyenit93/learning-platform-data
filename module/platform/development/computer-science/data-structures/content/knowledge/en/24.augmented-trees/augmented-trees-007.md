# Positional Treaps and Splitting–Merging a Sequence

In the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we use additional metadata inside tree nodes to support queries that ordinary search trees cannot answer directly. An important example is the **implicit treap**: the tree does not store fixed positional keys; instead, each element's position is determined by inorder traversal and subtree sizes.

An implicit treap represents a dynamic sequence. It combines:

- **Treap:** each node has a random priority; the tree obeys heap order by priority.
- **Inorder sequence:** traversing left – node – right yields elements in sequence order.
- **Augmentation:** the `size` field stores the number of nodes in the subtree, enabling rank-based positioning.
- **Split/merge:** splitting the tree at a position and joining two sequences without shifting individual elements.

When range reversal or range sums are needed, we can further augment it with a lazy tag and an aggregate. With independent random priorities, split, merge, insert, delete, and range queries have O(log n) expected cost; worst-case remains O(n).

Expected-time analysis typically assumes independent priorities from a continuous distribution. The sample code draws 64-bit pseudorandom integers; collision probability is tiny and a unique ID provides deterministic tie-breaking when collisions occur.

This lesson builds the implicit treap from first principles, explains its invariants, presents splitting–merging by element count, and then implements a sequence supporting positional access, insertion, deletion, range sum, and range reversal.

Within the module's scope, arrays and linked lists are foundational element storage; stacks and queues govern retrieval order; hash tables look up by key; trees and heaps organize data by relationships or priority; graphs represent relationships between vertices. An implicit treap is an augmented tree specialized for representing mutable-order sequences, complementing those structures when positional and range operations are needed.

## 1. Why use a positional treap?

Arrays support accessing an element at any index in O(1), yet inserting or deleting in the middle usually requires shifting O(n) elements.

Linked lists can insert or delete in O(1) once a pointer to the target node is known, yet finding the element at position k requires walking through preceding nodes, taking O(n).

A tree-based sequence representation can combine the strengths of trees:

- Find an element by position by following subtree sizes.
- Insert or delete by splitting the tree at the position and merging back.
- Detach a subsegment into its own tree and reattach it after processing.
- Maintain aggregates such as sum, minimum, or maximum over subtrees.

An implicit treap does this by letting inorder sequence represent sequence order.

### 1.1. Example sequence stored in a tree

Consider the sequence:

~~~text
[A, B, C, D, E]
~~~

One possible tree shape is:

~~~text
              C
            /   \
           A     E
            \   /
             B D
~~~

Inorder traversal:

1. Visit left subtree of C: A, B.
2. Visit C.
3. Visit right subtree: D, E.

The result is `[A, B, C, D, E]`.

The root node is not necessarily the middle element of the sequence. A node's position is determined by the number of nodes in its left subtree:

\[
index(node)=size(left(node))
\]

In the example, C has two nodes on its left and thus sits at index 2 (0-based).

### 1.2. Position is rank, not a stored key

In an ordinary BST, we compare keys to decide whether to go left or right. In an implicit treap, we compare the query position with the number of elements in the left subtree:

- If position is smaller than `size(left)`, go left.
- If position equals `size(left)`, the current node is the target element.
- If larger, go right with new position `index - size(left) - 1`.

Thus, there is no need to store `index` in each node. Inserting an element at the start of the sequence naturally shifts every subsequent element's position in inorder order without mass-updating index fields.

## 2. Two invariants of an implicit treap

Each node has the basic fields:

- `value`: element value.
- `priority`: random priority.
- `left`, `right`: left and right children.
- `size`: number of elements in the subtree rooted at the node.
- `total`: sum of values in the subtree, if sum queries are needed.
- `rev`: lazy flag indicating whether the subsegment needs order reversal.

An implicit treap has no BST invariant based on `value`. Values can repeat and do not dictate left/right branching.

### 2.1. Heap invariant by priority

We use a min-heap: a parent's priority is smaller than its children's priorities.

\[
priority(parent)\le priority(child)
\]

To make priority order total when two random numbers collide, the code uses a pair `(random_priority, unique_id)`. Each node has a distinct ID; this pair never collides.

### 2.2. Inorder invariant

The sequence order is the result of inorder traversal:

\[
sequence(T)=sequence(T.left)+[T.value]+sequence(T.right)
\]

Here the plus sign denotes sequence concatenation.

If a node has a left subtree containing 3 elements, that node comes after those 3 elements in the corresponding subsequence. This is the information that allows computing positions without keys.

### 2.3. Size invariant

\[
size(T)=1+size(T.left)+size(T.right)
\]

By convention, an empty tree has size 0.

Whenever left or right children change, size must be recomputed. The function is usually called `pull`:

~~~python
def pull(node):
    if node is not None:
        node.size = 1 + size(node.left) + size(node.right)
~~~

If you forget to update size after split, merge, insert, or delete, every positional operation can take the wrong branch.

### 2.4. Range-sum invariant

If every value is numeric and sum queries are needed:

\[
total(T)=total(T.left)+value(T)+total(T.right)
\]

An empty tree has sum 0.

After every structural change, `pull` must update both `size` and `total`. Addition is associative and commutative, so reversing order does not alter this aggregate.

## 3. Finding an element by position

Suppose we want to retrieve the element at index `k`, starting from 0.

At each node:

1. Compute `left_size = size(node.left)`.
2. If `k < left_size`, go left.
3. If `k == left_size`, return the value at the node.
4. If `k > left_size`, go right with `k -= left_size + 1`.

For example, if the left subtree has 4 elements:

- Indices 0–3 lie on the left.
- Index 4 is the current node.
- Indices 5 onward lie on the right.

Pseudocode:

~~~text
AT(root, k):
    node = root

    while node != null:
        left_size = size(node.left)

        if k < left_size:
            node = node.left
        else if k == left_size:
            return node.value
        else:
            k = k - left_size - 1
            node = node.right

    report invalid index
~~~

The number of steps is proportional to tree height. With a randomized treap, positional access has O(log n) expected time and O(n) worst-case time.

## 4. Split: splitting a tree by leading element count

`split(root, k)` divides the sequence represented by root into two trees:

- Left tree contains exactly the first k elements.
- Right tree contains the rest, from position k to the end.

Convention:

\[
0\le k\le size(root)
\]

When `k=0`, the left tree is empty and the right tree is the whole sequence. When `k=size(root)`, the left tree is the whole sequence and the right tree is empty.

### 4.1. Decision at the current node

Let:

\[
L=size(root.left)
\]

There are two cases:

**Case A: `k <= L`**

All first k elements lie inside the left subtree. Split the left subtree into `(a,b)`:

- `a` holds the first k elements.
- `b` holds the remainder of the left subtree.

The resulting right tree must be `b + [root.value] + root.right`, so attach `b` as the new left child of root. Return `(a, root)`.

**Case B: `k > L`**

root's left subtree together with root already holds `L+1` elements. The remaining count needed is:

\[
k'=k-L-1
\]

Split the right subtree into `(a,b)` by `k'` elements. The resulting left tree is `root.left + [root.value] + a`; attach `a` as the new right child of root. Return `(root,b)`.

### 4.2. Split illustration

Split the sequence:

~~~text
[A, B, C, D, E, F, G]
~~~

with `k=3`:

~~~text
left  = [A, B, C]
right = [D, E, F, G]
~~~

There is no need to traverse or copy individual elements. The algorithm follows a single path from root down to a subtree, updates a few links, and recomputes metadata along the unwinding path.

### 4.3. Pseudocode

~~~text
SPLIT(root, k):
    if root == null:
        return (null, null)

    push(root)
    L = size(root.left)

    if k <= L:
        (a, b) = SPLIT(root.left, k)
        root.left = b
        pull(root)
        return (a, root)
    else:
        (a, b) = SPLIT(root.right, k - L - 1)
        root.right = a
        pull(root)
        return (root, b)
~~~

The `push` function will be explained in the lazy reversal section. If no lazy tags are used, this function can be a no-op.

## 5. Merge: joining two sequences into one

`merge(left, right)` builds a treap representing the concatenation:

\[
sequence(result)=sequence(left)+sequence(right)
\]

There is no key-comparison condition like in an ordinary search treap's merge. The precondition here is that the two trees represent two sequence segments in the exact concatenation order; every element in `left` precedes every element in `right`.

### 5.1. Selecting the root by priority

- If either tree is empty, return the other tree.
- If `left`'s root priority is smaller, the left root remains the resulting root; just merge `left.right` with all of `right`.
- If `right`'s root priority is smaller, the right root becomes the resulting root; merge all of `left` with `right.left`.

After attaching, call `pull` to update `size` and aggregates.

~~~text
MERGE(left, right):
    if left == null:
        return right
    if right == null:
        return left

    if priority(left) < priority(right):
        push(left)
        left.right = MERGE(left.right, right)
        pull(left)
        return left
    else:
        push(right)
        right.left = MERGE(left, right.left)
        pull(right)
        return right
~~~

### 5.2. Why does merge preserve sequence order?

Suppose `left` has inorder `[A,B]` and `right` has inorder `[C,D]`.

If the left root is chosen, all elements of `left.left` still precede the left root; the newly merged part goes into the left root's right subtree, so it follows the left root. This merged part consists of `left.right` then `right`, preserving `[A,B,C,D]`.

The case of choosing the right root is symmetric. Merge does not alter relative order inside either tree and places the entire left sequence before the entire right sequence.

## 6. Inserting and deleting by position

### 6.1. Inserting at position k

To insert value `x` at position `k`:

1. `split(root, k)` into `left` and `right`.
2. Create a new node holding `x` and a random priority.
3. `root = merge(merge(left, new_node), right)`.

Valid indices range from 0 to n, where n means appending to the end of the sequence.

Example:

~~~text
Initial sequence: [A, B, D, E]
insert(index=2, value=C)

split at 2:
left  = [A, B]
right = [D, E]

merge(left, [C], right):
[A, B, C, D, E]
~~~

### 6.2. Deleting at position k

To delete the element at position `k`:

1. Split `root` at `k`: obtain `left` and `rest`.
2. Split `rest` at 1: obtain `middle` and `right`.
3. `middle` contains the exact single node to delete.
4. Retrieve the value from `middle`, then set `root = merge(left, right)`.

Example:

~~~text
Sequence: [A, B, C, D, E]
delete(index=2)

left   = [A, B]
middle = [C]
right  = [D, E]

merge(left, right):
[A, B, D, E]
~~~

Insertion and deletion require a few splits/merges, each following tree height. Expected cost is O(log n), worst-case is O(n).

## 7. Reversing a segment with lazy reversal

A classic application of an implicit treap is reversing a contiguous subsegment without swapping elements pairwise.

We add a lazy flag `rev` to each node.

### 7.1. Meaning of rev

If `node.rev == True`, the subtree rooted at node is marked for order reversal. To apply reversal to the entire subtree:

1. Swap the left and right children right at the node.
2. Flip the `rev` flag.

~~~python
def apply_reverse(node):
    if node is not None:
        node.left, node.right = node.right, node.left
        node.rev = not node.rev
~~~

Swapping the two children at node reverses the subtree's inorder sequence at the root level. The lazy flag records that both subtrees also need reversing when we descend into them.

### 7.2. Pushing lazy flags to children

Before split or merge descends into a node, we must push the reversal flag down to both children:

~~~python
def push(node):
    if node is not None and node.rev:
        apply_reverse(node.left)
        apply_reverse(node.right)
        node.rev = False
~~~

Because `apply_reverse` also swaps children and toggles the flag on the children, the entire subtree will be reversed properly as lower levels are visited.

### 7.3. Reversing segment [l, r)

Using half-open segment `[l,r)`:

1. `split(root, l)` → `left`, `tail`.
2. `split(tail, r-l)` → `middle`, `right`.
3. Mark `apply_reverse(middle)`.
4. Rejoin `merge(merge(left,middle),right)`.

Example:

~~~text
Sequence:       [A, B, C, D, E, F, G]
Reverse [2, 6): [A, B, F, E, D, C, G]
~~~

We only need to set one lazy flag at the root of the middle segment. There is no need to visit every element in the segment.

### 7.4. Which aggregates remain unchanged on reversal?

For sum, reversal does not change the result:

\[
sum(reverse(S))=sum(S)
\]

Therefore, the subtree's `total` does not need recomputing when reversal is applied. `size` also stays unchanged.

If an aggregate depends on order and the combination operation is non-commutative, such as string hashing or matrix multiplication, you must store both a forward aggregate and a backward aggregate. When reversing a segment, swap those two aggregate values. Never assume all metadata is invariant under reversal.

## 8. Python implementation: implicit treap for a dynamic sequence

The implementation below supports:

- Building a treap from an iterable in O(n) via monotonic stack/Cartesian tree.
- `at(index)`: access element by position.
- `insert(index, value)`: insert at position.
- `delete(index)`: delete and return value.
- `range_sum(left, right)`: sum over half-open range `[left,right)`.
- `reverse(left, right)`: reverse half-open range `[left,right)`.
- `to_list()`: convert back to a list in inorder order.
- `validate()`: verify heap priority, size, sum, and no duplicate/shared nodes.

Values in the example are numeric to support sums. Indices are 0-based and all query ranges are half-open `[left,right)`.

Priority is the pair `(random_64_bit, unique_id)`: the random part dictates shape, while the ID only breaks ties if the random part collides. We use min-heap priority.

The code uses union types `A | B` and `dataclass(slots=True)`, so it requires Python 3.10 or later. `random.Random` suits examples and normal workloads; if priorities are part of an adversarial security surface, evaluate the randomness source separately.

~~~python
from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(slots=True)
class Node:
    value: int | float
    priority: tuple[int, int]
    left: Node | None = None
    right: Node | None = None
    size: int = 1
    total: int | float = 0
    rev: bool = False

    def __post_init__(self):
        self.total = self.value


class ImplicitTreap:
    def __init__(self, values=(), seed=None):
        self.rng = random.Random(seed)
        self.next_id = 0
        nodes = [self._new_node(value) for value in values]
        self.root = self._build(nodes)

    def _new_node(self, value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError("Value must be numeric")

        node = Node(
            value=value,
            priority=(self.rng.getrandbits(64), self.next_id),
        )
        self.next_id += 1
        return node

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @staticmethod
    def _total(node):
        return 0 if node is None else node.total

    @classmethod
    def _pull(cls, node):
        if node is not None:
            node.size = (
                1
                + cls._size(node.left)
                + cls._size(node.right)
            )
            node.total = (
                cls._total(node.left)
                + node.value
                + cls._total(node.right)
            )

    @staticmethod
    def _apply_reverse(node):
        if node is not None:
            node.left, node.right = node.right, node.left
            node.rev = not node.rev

    @classmethod
    def _push(cls, node):
        if node is not None and node.rev:
            cls._apply_reverse(node.left)
            cls._apply_reverse(node.right)
            node.rev = False

    @classmethod
    def _build(cls, nodes):
        """Build Cartesian tree in inorder sequence in O(n)."""
        stack = []

        for node in nodes:
            last = None

            while stack and node.priority < stack[-1].priority:
                last = stack.pop()

            node.left = last

            if stack:
                stack[-1].right = node

            stack.append(node)

        root = stack[0] if stack else None

        # Compute size and total in postorder without recursion.
        if root is not None:
            work = [(root, False)]

            while work:
                node, visited = work.pop()

                if visited:
                    cls._pull(node)
                else:
                    work.append((node, True))
                    if node.right is not None:
                        work.append((node.right, False))
                    if node.left is not None:
                        work.append((node.left, False))

        return root

    @classmethod
    def _split(cls, root, k):
        """Split into (left, right) where left has exactly the first k elements."""
        if root is None:
            return None, None

        cls._push(root)
        left_size = cls._size(root.left)

        if k <= left_size:
            left, middle = cls._split(root.left, k)
            root.left = middle
            cls._pull(root)
            return left, root

        middle, right = cls._split(
            root.right,
            k - left_size - 1,
        )
        root.right = middle
        cls._pull(root)
        return root, right

    @classmethod
    def _merge(cls, left, right):
        """Concatenate sequence(left) before sequence(right)."""
        if left is None:
            return right
        if right is None:
            return left

        if left.priority < right.priority:
            cls._push(left)
            left.right = cls._merge(left.right, right)
            cls._pull(left)
            return left

        cls._push(right)
        right.left = cls._merge(left, right.left)
        cls._pull(right)
        return right

    def _check_position(self, index, allow_end=False):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("Position must be an integer")

        upper = self._size(self.root) if allow_end else self._size(self.root) - 1
        if index < 0 or index > upper:
            raise IndexError("Position outside sequence")

    def _check_range(self, left, right):
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
        ):
            raise TypeError("Range bounds must be integers")

        n = self._size(self.root)
        if left < 0 or right < left or right > n:
            raise IndexError("Range must satisfy 0 <= left <= right <= n")

    def __len__(self):
        return self._size(self.root)

    def at(self, index):
        self._check_position(index)
        node = self.root
        k = index

        while node is not None:
            self._push(node)
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.value
            else:
                k -= left_size + 1
                node = node.right

        raise RuntimeError("Size invariant violated")

    def insert(self, index, value):
        self._check_position(index, allow_end=True)
        left, right = self._split(self.root, index)
        new_node = self._new_node(value)
        self.root = self._merge(
            self._merge(left, new_node),
            right,
        )

    def delete(self, index):
        self._check_position(index)

        left, rest = self._split(self.root, index)
        middle, right = self._split(rest, 1)

        if middle is None:
            raise RuntimeError("Target element to delete not found")

        self._push(middle)
        removed_value = middle.value
        self.root = self._merge(left, right)
        return removed_value

    def range_sum(self, left, right):
        self._check_range(left, right)

        first, rest = self._split(self.root, left)
        middle, last = self._split(rest, right - left)

        answer = self._total(middle)
        self.root = self._merge(
            self._merge(first, middle),
            last,
        )
        return answer

    def reverse(self, left, right):
        self._check_range(left, right)

        first, rest = self._split(self.root, left)
        middle, last = self._split(rest, right - left)

        self._apply_reverse(middle)
        self.root = self._merge(
            self._merge(first, middle),
            last,
        )

    def to_list(self):
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                self._push(node)
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append(node.value)
            node = node.right

        return result

    def validate(self):
        """Verify heap, size, sum, and cycle/node-sharing-free structure."""
        if self.root is None:
            return True

        seen = set()
        computed = {}
        work = [(self.root, False)]

        while work:
            node, visited = work.pop()
            identity = id(node)

            if not visited:
                if identity in seen:
                    return False
                seen.add(identity)

                if node.left is not None:
                    if node.priority > node.left.priority:
                        return False
                if node.right is not None:
                    if node.priority > node.right.priority:
                        return False

                work.append((node, True))
                if node.right is not None:
                    work.append((node.right, False))
                if node.left is not None:
                    work.append((node.left, False))
            else:
                left_size, left_total = (
                    computed.get(id(node.left), (0, 0))
                )
                right_size, right_total = (
                    computed.get(id(node.right), (0, 0))
                )

                expected_size = 1 + left_size + right_size
                expected_total = left_total + node.value + right_total

                if node.size != expected_size:
                    return False
                if node.total != expected_total:
                    return False

                computed[identity] = (
                    expected_size,
                    expected_total,
                )

        return True
~~~

## 9. Usage example

~~~python
sequence = ImplicitTreap(
    [10, 20, 30, 40, 50, 60],
    seed=2026,
)

assert len(sequence) == 6
assert sequence.at(0) == 10
assert sequence.at(3) == 40
assert sequence.range_sum(1, 4) == 90
assert sequence.validate()

# Reverse range [1, 5): 20, 30, 40, 50 becomes 50, 40, 30, 20.
sequence.reverse(1, 5)
assert sequence.to_list() == [10, 50, 40, 30, 20, 60]
assert sequence.range_sum(1, 5) == 140
assert sequence.validate()

# Insert 35 at position 2.
sequence.insert(2, 35)
assert sequence.to_list() == [10, 50, 35, 40, 30, 20, 60]
assert sequence.validate()

# Delete element at position 4 (value 30).
removed = sequence.delete(4)
assert removed == 30
assert sequence.to_list() == [10, 50, 35, 40, 20, 60]
assert sequence.range_sum(1, 5) == 145
assert sequence.validate()

# Empty range is valid: sum is 0 and reversing does not alter sequence.
assert sequence.range_sum(3, 3) == 0
sequence.reverse(3, 3)
assert sequence.validate()
~~~

The range `[1,5)` includes positions 1, 2, 3, 4 and excludes position 5. Using half-open ranges keeps segment length equal to `right-left` while representing an empty segment as `left == right`.

## 10. Why build a Cartesian tree in O(n)?

If we build a treap by calling `insert` n times, expected time is O(n log n). When the entire sequence is already given in inorder order, we can build a Cartesian tree using a monotonic stack:

1. Process nodes in exact sequence order.
2. For a new node, pop stack-top nodes whose priority is larger than the new priority.
3. The last popped node becomes the left subtree of the new node.
4. If the stack still has elements, set the new node as the right child of the stack top.
5. Push the new node onto the stack.

Each node is pushed onto the stack once and popped at most once, so total time is O(n). Then a postorder traversal computes `size` and `total`, also in O(n).

This is a classic example of combining a known inorder sequence with heap order to construct a Cartesian tree.

## 11. Complexity analysis

Let `n` be the current number of elements and `h` be the treap height.

| Operation | Paths / steps | Expected | Worst-case |
|---|---:|---:|---:|
| Build from existing sequence via Cartesian stack | Each node pushed/popped at most once | O(n) | O(n) |
| `at(k)` | One root-to-leaf path | O(log n) | O(n) |
| `split(root,k)` | One path down tree | O(log n) | O(n) |
| `merge(left,right)` | One boundary path between two trees | O(log n) | O(n) |
| `insert(k,x)` | Two splits/merges | O(log n) | O(n) |
| `delete(k)` | Two splits and one merge | O(log n) | O(n) |
| `range_sum(l,r)` | Two splits and two merges | O(log n) | O(n) |
| `reverse(l,r)` | Two splits and two merges | O(log n) | O(n) |
| `to_list()` | Visit all nodes | O(n) | O(n) |
| `validate()` | Visit all nodes | O(n) | O(n) |

Tree storage memory is O(n). Temporary stacks during traversal or tree construction can take O(n). Recursive split/merge operations use O(h) call stack, O(log n) expected yet O(n) worst-case.

Randomization only gives expected bounds. If O(log n) worst-case guarantees are needed, a deterministic balanced tree supporting order statistics and corresponding lazy propagation is required.

## 12. Extending aggregates and lazy tags

An implicit treap is a general design pattern: each node stores its subtree aggregate, and any child change must call `pull`.

Common aggregates:

| Need | Node metadata | Note |
|---|---|---|
| Count elements | `size` | Required for all positional queries |
| Range sum | `total` | Addition is associative and commutative |
| Range min/max | `minimum`, `maximum` | Must recompute from two children and node value |
| Range hash | Forward and backward hashes | Must adjust when reversing order |
| Range reversal | `rev` | Lazy tag swaps both children and propagates down |

When adding other lazy tags, such as adding a constant to all values in a range, you must determine how the tag affects the aggregate. For sum, adding `delta` to every element of a subtree of `size` elements increases total by `delta * size`.

With multiple lazy tags, application order can matter. For instance, assigning all elements to one value and then adding an offset is not equivalent across all tag composition orders. You must define clear tag composition rules.

### 12.1. Non-commutative aggregates under reversal

For sums, element order does not affect the result. Yet for string hashes, concatenation, or matrix transformations, reversing a sequence can change the aggregate.

One way to handle this is to store:

- `forward`: aggregate in current inorder order.
- `backward`: aggregate when read in reverse order.

When applying reversal, swap `forward` and `backward`, while swapping both children and toggling the lazy flag. This enables maintaining many order-sensitive aggregates.

## 13. Comparison with other structures

| Structure | Positional access | Middle insert/delete | Range reversal | Notes |
|---|---:|---:|---:|---|
| Dynamic array | O(1) | O(n) | O(r-l) | Good cache locality |
| Doubly linked list | O(n) to locate position | O(1) once node is known | O(r-l) or link flipping | No fast rank |
| Fenwick tree | Does not store dynamic sequence this way | Not directly | Not directly | Good for prefix/range aggregates over fixed indices |
| Segment tree | Range query O(log n) | Usually does not support arbitrary positional insert | Can add lazy tag, does not resize dynamically | Indices usually fixed |
| Implicit treap | O(log n) expected | O(log n) expected | O(log n) expected with lazy reverse | Supports variable-length sequences |

An implicit treap is especially suitable when element order changes frequently: text editors, undo/redo operation lists, sequence buffers, or range-processing problems requiring cutting, moving, and reversing subsegments.

## 14. Common mistakes

1. **Storing fixed indices in each node.** Inserting at the front would force updating many indices; an implicit treap infers position from `size`.
2. **Confusing an implicit treap with a value-ordered BST.** Left/right branches are determined by inorder rank, not `value`.
3. **Using the wrong split convention.** `split(root,k)` must return exactly the first k elements in the left tree.
4. **Merging two sequences in reverse order.** `merge(left,right)` always joins all of left before right.
5. **Forgetting to update size after child changes.** `at`, split, and all positional operations will break.
6. **Forgetting to update aggregates inside pull.** Sum or min/max queries will read stale data.
7. **Not pushing lazy reversal before descending.** Split/merge may observe child order before the pending reversal is propagated.
8. **Swapping children without toggling the rev flag.** Subtrees will not be reversed recursively.
9. **Pushing rev without clearing the flag on the parent node.** The tag can be applied repeatedly.
10. **Assuming sum changes when reversing a segment.** Sum stays the same, though order-dependent aggregates may change.
11. **Confusing closed `[l,r]` with half-open `[l,r)`.** Code in this lesson uses half-open ranges of length `r-l`.
12. **Not handling empty ranges.** For `[l,l)`, split/merge must leave the sequence intact and return sum 0.
13. **Not handling insertion at the end of the sequence.** `insert(n,x)` is a valid position.
14. **Not handling priority ties.** A total order or tie-breaking rule is needed for a consistent heap.
15. **Treating expected O(log n) as worst-case O(log n).** A treap can skew and take O(n) per operation.
16. **Using recursion without considering worst-case height.** For large data or strict reliability requirements, consider an explicit stack or guaranteed balanced structure.

## 15. Self-check

**Question 1.** How does an implicit treap represent sequence order?

**Answer:** The tree's inorder traversal order is the order of elements in the sequence.

**Question 2.** Why is there no need to store a fixed index in each node?

**Answer:** Position is inferred from the number of nodes in the left subtree and subtree sizes along the path.

**Question 3.** How is the `size` field computed?

**Answer:** `1 + size(left) + size(right)`, with an empty tree having size 0.

**Question 4.** What does `at(k)` base its left or right decision on?

**Answer:** Comparing k with `size(left)`; if going right, subtract `size(left)+1`.

**Question 5.** Which sequence does `split(root,k)` return in the left tree?

**Answer:** Exactly the first k elements of the original sequence.

**Question 6.** What does `merge(left,right)` mean?

**Answer:** Concatenate the entire sequence represented by left before the entire sequence represented by right.

**Question 7.** Why does merge not need to compare element values?

**Answer:** Sequence order is already determined by the relative order of the two segments; merge only picks the root by priority to maintain the heap invariant.

**Question 8.** What steps perform insertion at position k?

**Answer:** Split at k, create a new node, merge the left tree with the new node, then merge that result with the right tree.

**Question 9.** How is deletion at position k performed?

**Answer:** Split at k, split the remainder at 1 to isolate the node to delete, then merge the remaining two parts.

**Question 10.** What information does lazy reversal store?

**Answer:** A flag indicating the subtree needs order reversal; when applied, swap both children and mark children to propagate reversal downward.

**Question 11.** Why must push happen before split or merge?

**Answer:** So the order of the two subtrees reflects any pending reversal before the algorithm descends and alters links.

**Question 12.** Why does a sum aggregate not change on reversal?

**Answer:** Addition is commutative, so element order does not affect the sum.

**Question 13.** For half-open range `[l,r)`, what is the segment length?

**Answer:** `r-l`; the range is empty when `l == r`.

**Question 14.** What are the expected and worst-case costs of split/merge?

**Answer:** O(log n) expected time under random priorities, O(n) worst-case by tree height.

**Question 15.** Why can a Cartesian tree be built from a sequence and priorities in O(n)?

**Answer:** Each node is pushed and popped at most once in the monotonic stack; postorder metadata calculation also visits each node once.

## Key takeaways

- An implicit treap uses inorder order to represent sequence order; position is inferred from `size(left)`.
- `size = 1 + size(left) + size(right)` is the core metadata for positional queries.
- `split(root,k)` detaches exactly the first k elements; `merge(left,right)` joins two sequences in order.
- Insertions and deletions are built from split/merge rather than shifting an entire block of elements.
- Lazy reversal reverses a segment via two splits, one flag toggle, and merges.
- Aggregates like sum are maintained in `pull`; reversal preserves sum yet can change order-sensitive aggregates.
- A Cartesian stack builds a treap from an existing sequence in O(n).
- With random priorities, positional and range operations take O(log n) expected time, yet O(n) worst-case.
