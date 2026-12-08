# Randomizing Structure Shape Rather Than Just Randomizing Input

In the **Randomized Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, we explore how to use randomness to control the internal shape of a data structure. The goal is to prevent input data ordering from causing a structure that is expected to be fast to degenerate.

A familiar example is the binary search tree (BST). If keys are inserted sequentially in ascending order, the tree can degrade into a linked list: both search and updates can take O(n). Shuffling the input order before building the tree gives the tree a random shape in a one-time build, but it does not completely solve subsequent updates.

A **treap** randomizes the structure directly: each key has an independent random priority. The tree simultaneously obeys:

- BST order by key: keys in the left subtree are smaller than the node, and keys in the right subtree are larger than the node.
- Heap order by priority: a parent's priority has higher precedence than its children's priorities.

With distinct priorities, a set of `(key, priority)` pairs uniquely determines a treap, regardless of the insertion order used to build the tree. If priorities are independent random values, the tree's shape has the properties of a random BST: its height and operations have expected O(log n) cost. However, the worst-case is still O(n); randomization provides probabilistic guarantees, not a strictly balanced structure.

This lesson distinguishes between randomizing input and randomizing structure, establishes treap invariants, implements split/merge/insert/delete and rank-based element queries, and then looks at skip lists as another structure that also randomizes its shape.

In the broader landscape of data structures, arrays and linked lists store elements; stacks and queues govern access order; hash tables look up by key; trees and heaps organize data hierarchically or by priority; graphs represent relationships between vertices. Treaps and skip lists are ways to maintain key order using a randomly chosen shape.

## 1. The problem: input can cause a tree to degenerate

A BST stores keys in order:

- Every key in the left subtree is smaller than the key at the node.
- Every key in the right subtree is larger than the key at the node.

When keys are inserted in a favorable order, the tree can remain shallow:

~~~text
Insert: 4, 2, 6, 1, 3, 5, 7

          4
        /   \
       2     6
      / \   / \
     1   3 5   7
~~~

However, if keys are inserted in ascending order:

~~~text
Insert: 1, 2, 3, 4, 5, 6, 7

1
 \
  2
   \
    3
     \
      4
       \
        5
         \
          6
           \
            7
~~~

The tree becomes a straight line. Searching for the largest key must traverse nearly every node.

With `n` nodes:

| Tree state | Height | Search |
|---|---:|---:|
| Balanced tree | O(log n) | O(log n) |
| Degenerate tree (straight line) | O(n) | O(n) |

An ordinary BST does not self-guarantee its height. Its performance depends on the shape created by the insertion order.

## 2. Shuffling input and randomizing structure are two different approaches

One way to reduce the risk of BST degeneration is to shuffle the list of keys before insertion.

### 2.1. Randomize input: shuffling insertion order

Suppose the fixed key set is `{1,2,3,4,5,6,7}`. We shuffle it into a random permutation and then insert them one by one into an ordinary BST.

If the permutation is uniformly random, each key has a chance to appear at different positions. The resulting tree has the same distribution as a BST built from a random order, so its expected height is O(log n).

However, this approach has limitations:

- It mainly helps during the initial construction phase.
- Keys added later are not automatically shuffled with existing keys.
- If future update order is adversarial, the tree can still become skewed.
- To rebuild by shuffling, we must collect all keys and reconstruct the entire tree.

Input shuffling is a technique for randomizing **the order in which data enters the algorithm**.

### 2.2. Randomize structure: attaching randomness to each node

A randomized structure can make random decisions on its own when creating or updating nodes:

- A treap assigns a random priority to each key and uses it to decide which node sits higher.
- A skip list chooses a random height for each node, thereby deciding which levels the node appears in.
- Some randomized mergeable heaps choose branches or merge order by coin flips.

Randomness becomes part of the structure's state. When inserting or deleting, the invariants are maintained using those decisions.

### 2.3. Direct comparison

| Criterion | BST after shuffling input | Shape-randomized Treap |
|---|---|---|
| Random decision | Permuting keys before building | Priority attached to each node |
| Shape after build | Random if insertion order is random | Determined by the set of key-priority pairs |
| Adding keys later | Insert into BST using regular rules | Assign new priority and restore invariants |
| Insertion order dependence | Yes | Shape distribution is independent of insertion order if priorities are sampled independently; for the same key-priority pairs, the final shape is unique |
| Cost | Expected O(n log n) build after shuffling | Expected O(log n) per operation |
| Worst-case | O(n) | O(n) |

Both approaches can produce a tall tree in a specific run. The difference is that a treap retains the randomization mechanism throughout the structure's update lifecycle.

## 3. Treap: combining BST and heap

The name **treap** is a portmanteau of *tree* and *heap*. Each node stores at least:

- `key`: the key used for BST ordering.
- `priority`: the random value used for heap ordering.
- `left`, `right`: the two children.
- `size`: the number of nodes in the subtree rooted at the current node, if rank queries are needed.

We use **min-heap priority**: a smaller priority is placed higher.

### 3.1. Two invariants

**BST invariant**

For each node `x`:

\[
key(y)<key(x)\quad \forall y\in left(x)
\]

\[
key(z)>key(x)\quad \forall z\in right(x)
\]

**Heap invariant**

For each parent node `x` and child `c`:

\[
priority(x)\le priority(c)
\]

To ensure comparisons are always deterministic even when two random priorities collide, the implementation uses the pair `(priority, key)` as the total priority order. Since keys are unique, these pairs never collide.

### 3.2. Example of a valid treap

Suppose the nodes have the following key-priority pairs:

| Key | Priority |
|---:|---:|
| 10 | 3 |
| 20 | 8 |
| 25 | 5 |
| 30 | 12 |
| 40 | 15 |

A treap satisfying both invariants has the shape:

~~~text
             (10, p=3)
                   \
                 (25, p=5)
                /        \
          (20, p=8)    (30, p=12)
                            \
                           (40, p=15)
~~~

An inorder traversal yields keys in ascending order: 10, 20, 25, 30, 40. At the same time, priorities increase from parent to child. Node 25 sits above 20 because priority 5 takes precedence over priority 8, even though 20 is smaller than 25 in key order.

### 3.3. Why do random priorities produce a tree balanced in expectation?

Suppose each key has an independent priority drawn from the same continuous distribution. Then the relative order of priorities is a uniformly random permutation.

This is the theoretical analysis model. The sample code uses 64-bit random integers; a finite domain can produce collisions, so the pair `(priority, key)` is used to establish a stable total order.

In a treap:

- The node with the smallest priority in a range of keys becomes the root of that range.
- Keys smaller than the root reside in the left subtree.
- Keys larger than the root reside in the right subtree.
- The rule continues recursively on the two subranges.

This is precisely how a BST built from a random insertion permutation selects roots and partitions key ranges. Therefore, a treap with independent priorities has the same shape distribution as a random BST.

Result:

- Expected height O(log n).
- Search, insert, and delete take O(log n) expected time.
- The worst case still has height n-1 and O(n) operations.

This is an expectation over the priority choices. It is not a worst-case bound for every seed.

## 4. Shape is determined by key-priority pairs

An important property of a treap: if all keys are distinct and all priorities are fixed, the valid treap is unique.

A treap can be understood as a **Cartesian tree** of the pairs:

- Inorder sequence is the ascending order of `key`.
- Heap order is the ascending order of `priority`.

Because these two orders together determine a unique Cartesian tree, any way of inserting the same set of key-priority pairs produces the same final shape, provided the algorithm properly maintains both invariants.

Note the difference between two statements:

1. **Fixing the `(key, priority)` pairs:** the final result does not depend on insertion order.
2. **Only fixing the seed of the random number generator and then inserting in different orders:** if each insertion draws the next priority from the RNG, which key receives which priority can change with the insertion order. The shape distribution is still the desired random distribution, but the specific tree is not necessarily identical.

If an application needs the same key to always receive the same priority across multiple builds, it needs a stable pseudorandom priority function based on key and seed, or must store a separate priority mapping. Do not confuse sequential RNG reproducibility with a treap's insertion-order independence.

## 5. Treap operations

We can maintain a treap using two fundamental operations:

- `split(root, key)`: splits the tree into keys smaller than `key` and keys greater than or equal to `key`.
- `merge(left, right)`: merges two trees when every key in `left` is smaller than every key in `right`.

Both operations re-select roots based on the BST and heap invariants.

### 5.1. Split

`split(root, key)` returns `(left, right)`:

- `left` contains all keys `< key`.
- `right` contains all keys `>= key`.

If the key at the root is smaller than `key`, the root belongs to the left tree; we recursively split its right subtree. Otherwise, the root belongs to the right tree; we recursively split its left subtree.

~~~text
split(T, key=25)

Initial tree T
       |
       +----> left: all keys < 25
       |
       +----> right: all keys >= 25
~~~

After modifying children, we must update the node's `size` so the subtree size invariant remains accurate.

### 5.2. Merge

`merge(left, right)` requires that every key in `left` is smaller than every key in `right`.

- If one tree is empty, return the other tree.
- If the left root has higher-precedence priority, the left root becomes the resulting root; merge its right subtree with `right`.
- If the right root has higher-precedence priority, the right root becomes the resulting root; merge `left` with its left subtree.

Because we always choose the root with better priority, the heap invariant is preserved. Because all left keys are smaller than all right keys, the BST invariant is also preserved.

### 5.3. Insert

To insert a new key:

1. Search for the key first; if it already exists, update its value according to the API policy.
2. Create a new node with a random priority.
3. `split(root, key)` into trees of smaller and larger keys.
4. `merge(left, new_node)`.
5. `merge(result, right)`.

With unique keys, the new node sits right between the two parts in BST order; merge places it at the appropriate position according to priority.

### 5.4. Delete

To delete a key:

1. Find the node with the key to delete.
2. At that node's position, combine its left and right subtrees using `merge`.
3. Attach the resulting tree back into the node's old position.

Because all left keys are smaller than the deleted key and all right keys are larger than it, the precondition of `merge(left,right)` is satisfied.

### 5.5. Search

Searching is identical to a regular BST, comparing only keys:

- Smaller: go left.
- Larger: go right.
- Equal: found.

Priority does not participate in search queries. It only controls the tree shape via insert/delete.

## 6. Implementing Treap in Python

The following implementation uses:

- Unique integer keys.
- `random.Random(seed)` so the priority sequence is reproducible during testing.
- Min-heap priority.
- The `(priority, key)` pair to handle duplicate priorities.
- `size` at each node to support `kth(k)` in ascending order, with 0-based `k`.

The code uses union types `A | B` and `dataclass(slots=True)`, requiring Python 3.10 or higher.

~~~python
from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(slots=True)
class TreapNode:
    key: int
    value: object
    priority: int
    left: TreapNode | None = None
    right: TreapNode | None = None
    size: int = 1


class Treap:
    def __init__(self, seed=None):
        self.root: TreapNode | None = None
        self.rng = random.Random(seed)

    @staticmethod
    def _check_key(key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @classmethod
    def _pull(cls, node):
        if node is not None:
            node.size = (
                1
                + cls._size(node.left)
                + cls._size(node.right)
            )

    @staticmethod
    def _priority_order(node):
        # Min-heap: smaller priority sits higher.
        # Unique key serves as tie-breaker if priorities collide.
        return (node.priority, node.key)

    @classmethod
    def _above(cls, first, second):
        return (
            cls._priority_order(first)
            < cls._priority_order(second)
        )

    @classmethod
    def _split(cls, root, key):
        """Return (left, right): left.key < key <= right.key."""
        if root is None:
            return None, None

        if root.key < key:
            root.right, right = cls._split(root.right, key)
            cls._pull(root)
            return root, right

        left, root.left = cls._split(root.left, key)
        cls._pull(root)
        return left, root

    @classmethod
    def _merge(cls, left, right):
        """Merge when every key on the left is smaller than every key on the right."""
        if left is None:
            return right
        if right is None:
            return left

        if cls._above(left, right):
            left.right = cls._merge(left.right, right)
            cls._pull(left)
            return left

        right.left = cls._merge(left, right.left)
        cls._pull(right)
        return right

    def _find_node(self, key):
        node = self.root

        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node

        return None

    def contains(self, key):
        self._check_key(key)
        return self._find_node(key) is not None

    def get(self, key):
        self._check_key(key)
        node = self._find_node(key)
        if node is None:
            raise KeyError(key)
        return node.value

    def insert(self, key, value):
        """Insert a new key; if it already exists, update value.

        Returns True if a new node was added, False if an existing node was updated.
        """
        self._check_key(key)
        existing = self._find_node(key)

        if existing is not None:
            existing.value = value
            return False

        new_node = TreapNode(
            key=key,
            value=value,
            priority=self.rng.getrandbits(64),
        )

        left, right = self._split(self.root, key)
        self.root = self._merge(
            self._merge(left, new_node),
            right,
        )
        return True

    @classmethod
    def _delete(cls, root, key):
        if root is None:
            return None, False

        if key < root.key:
            root.left, removed = cls._delete(root.left, key)
            cls._pull(root)
            return root, removed

        if key > root.key:
            root.right, removed = cls._delete(root.right, key)
            cls._pull(root)
            return root, removed

        # Found the exact node: join its two subtrees together.
        return cls._merge(root.left, root.right), True

    def delete(self, key):
        self._check_key(key)
        self.root, removed = self._delete(self.root, key)
        return removed

    def kth(self, k):
        """Retrieve the element with rank k (0-based) in ascending key order."""
        if not isinstance(k, int) or isinstance(k, bool):
            raise TypeError("k must be an integer")
        if k < 0 or k >= self._size(self.root):
            raise IndexError("Rank out of range")

        node = self.root

        while node is not None:
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.key, node.value
            else:
                k -= left_size + 1
                node = node.right

        raise RuntimeError("Treap size invariant violated")

    def items(self):
        """Inorder traversal, returning pairs in ascending key order."""
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append((node.key, node.value))
            node = node.right

        return result

    def __len__(self):
        return self._size(self.root)

    def validate(self):
        """Verify BST, heap priority, size, and that no node is reused."""
        seen = set()

        def walk(node, lower, upper, parent_order):
            if node is None:
                return True, 0

            identity = id(node)
            if identity in seen:
                return False, 0
            seen.add(identity)

            if lower is not None and node.key <= lower:
                return False, 0
            if upper is not None and node.key >= upper:
                return False, 0

            order = self._priority_order(node)
            if parent_order is not None and parent_order > order:
                return False, 0

            left_ok, left_size = walk(
                node.left, lower, node.key, order
            )
            if not left_ok:
                return False, 0

            right_ok, right_size = walk(
                node.right, node.key, upper, order
            )
            if not right_ok:
                return False, 0

            expected_size = 1 + left_size + right_size
            if node.size != expected_size:
                return False, 0

            return True, expected_size

        valid, counted = walk(self.root, None, None, None)
        return valid and counted == len(self)
~~~

## 7. Operation example and invariant verification

~~~python
tree = Treap(seed=2026)

for key, value in [
    (40, "forty"),
    (10, "ten"),
    (70, "seventy"),
    (20, "twenty"),
    (60, "sixty"),
    (30, "thirty"),
    (50, "fifty"),
]:
    assert tree.insert(key, value)

assert tree.validate()
assert len(tree) == 7

# Search by key.
assert tree.contains(30)
assert tree.get(30) == "thirty"
assert not tree.contains(99)

# Inorder always returns keys in ascending order despite random tree shape.
assert [key for key, _ in tree.items()] == [
    10, 20, 30, 40, 50, 60, 70
]

# kth uses subtree size.
assert tree.kth(0) == (10, "ten")
assert tree.kth(3) == (40, "forty")
assert tree.kth(6) == (70, "seventy")

# Inserting a duplicate key only updates value without creating a second node.
assert not tree.insert(30, "THIRTY")
assert tree.get(30) == "THIRTY"
assert len(tree) == 7
assert tree.validate()

# Deleting an existing key and a non-existent key.
assert tree.delete(40)
assert not tree.delete(99)
assert tree.validate()
assert len(tree) == 6

assert [key for key, _ in tree.items()] == [
    10, 20, 30, 50, 60, 70
]
~~~

`validate()` checks three key invariants:

- Strict BST order.
- Min-heap order of `(priority, key)` pairs.
- `size = 1 + size(left) + size(right)` at every node.

The function also detects if a node object is linked in multiple places. The validator traverses the entire tree, taking O(n); use it only during testing or debugging.

## 8. Priority randomization and insertion-order independence

### 8.1. Priority must be independent of key

If priority is assigned directly from the key, such as `priority = key`, priorities are no longer independently random. Ascending keys can systematically produce a skewed structure.

We need a source of randomness separate from key order. In the Python example, `random.Random(seed).getrandbits(64)` generates 64-bit pseudorandom priorities.

### 8.2. Duplicate priorities

Priorities are drawn from a finite domain, so theoretically they can collide. If only priority is compared, the heap order can be indeterminate when two priorities are equal.

The implementation uses `(priority, key)` as a total order. Because keys are unique, two pairs never collide. Priority ties are handled consistently; with a 64-bit domain, the collision probability is tiny, yet we do not rely on a zero-probability assumption to preserve the invariant.

### 8.3. Reproducing results with a seed

Using a fixed seed reproduces the same priority sequence when rerun with the same insertion order. This is useful for:

- Repeatable testing.
- Bug reproduction.
- Comparing two implementations.
- Illustrating a specific treap shape.

A fixed seed does not make priorities newly random on each run; it simply makes the pseudorandom sequence reproducible.

### 8.4. Randomness is not security

`random.Random` is suitable for data structures in this lesson and many ordinary workloads, but it is not a cryptographic random number generator. If the structure is exposed to adversarial users and priorities can be inferred, they can craft unfavorable workloads.

When unpredictability is required, use a cryptographic source of randomness such as `secrets.randbits()` or a cryptographic pseudorandom function with a secret key; `random.Random` with a secret seed is still not a cryptographic generator. Even so, a treap still has O(n) worst-case; if a system requires worst-case guarantees, a deterministic balanced tree such as an AVL or red-black tree is more appropriate.

## 9. Skip list: another way to randomize shape

A treap is not the only structure that embeds randomness into its shape. A **skip list** organizes nodes into multiple levels:

- Level 0 contains all keys in ascending order.
- A node may also appear at higher levels.
- A node's height is chosen randomly, typically following a geometric distribution.
- When searching, we move horizontally on the current level until the next step would exceed the target key, then drop down to a lower level.

Illustrative example:

~~~text
Level 2:  HEAD --------------------> 30 --------> NIL
Level 1:  HEAD ------> 10 ---------> 30 --------> 50 --> NIL
Level 0:  HEAD --> 5 -> 10 -> 20 -> 30 -> 40 -> 50 --> NIL
~~~

Nodes appearing at higher levels act as shortcuts. Random heights make the expected number of search steps O(log n). With a fixed promotion probability such as 1/2, the expected number of levels grows as O(log n), and expected memory is O(n).

| Criterion | Treap | Skip list |
|---|---|---|
| Randomization method | Random priority determines parent-child | Random height determines levels |
| Data ordering | BST by key | Ordered list at each level |
| Expected search | O(log n) | O(log n) |
| Expected insert/delete | O(log n) | O(log n) |
| Worst-case | O(n) | O(n) |
| Primary metadata | Priority and left/right children | Height and level pointers |
| Rank queries | Convenient when storing subtree size | Requires storing additional span/link length |

A skip list randomizes the number of levels for each node, while a treap randomizes priority order to determine the tree structure.

## 10. Expected, worst-case, and adversary models

When saying an operation takes O(log n) expected time, we are taking the expectation over the structure's random decisions.

This differs from three concepts:

- **Worst-case:** the maximum cost over all possible shapes.
- **Expected:** the average over the assumed random distribution.
- **Amortized:** the average cost over a sequence of operations, not necessarily involving probability.

For a treap using independent random priorities:

| Operation | Expected | Worst-case |
|---|---:|---:|
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| `kth` when storing subtree size | O(log n) | O(n) |
| Memory | O(n) | O(n) |

A sequence of priorities can happen to increase or decrease monotonically with key order, turning the treap into nearly a straight line. The probability of a bad shape is very low with sufficiently good random priorities, but it is not zero.

If an adversary can observe priorities and choose keys or operations adaptively based on the tree state, the independence assumption between input and randomness may no longer hold. Expected bounds should not be advertised as guarantees against every adversary.

## 11. Which structure to choose?

| Need | Suitable choice |
|---|---|
| Need O(log n) worst-case guarantee | AVL tree or red-black tree |
| Want a simple BST with low expected height | Treap |
| Want a multi-level list-like structure | Skip list |
| Static data, can shuffle before building BST | BST from random insertion order |
| Need exact-key lookup with good average | Hash table |
| Need min/max queries or extracting highest-priority element | Heap |
| Need range queries on an array | Fenwick tree, segment tree, or block decomposition depending on workload |

A treap is a useful choice when you need traversable order, predecessor/successor queries, or order statistics, while wanting an implementation shorter than deterministic balanced trees.

If a system requires strict latency bounds and cannot tolerate a single O(n) operation, a pure treap does not provide enough guarantee. In that case, choose a structure with a deterministic balancing invariant.

## 12. Common pitfalls

1. **Shuffling the input only once and assuming all future updates remain random.** An ordinary BST can still become skewed after subsequent insertions.
2. **Assigning priorities directly related to keys.** Priorities must be independent of key order to produce the desired shape distribution.
3. **Maintaining only the BST invariant and forgetting the heap invariant.** A treap must satisfy both simultaneously.
4. **Using max-heap in one operation and min-heap in another.** The priority convention must be consistent.
5. **Merging two trees that do not satisfy the condition that all left keys are smaller than all right keys.** This breaks the BST invariant.
6. **Failing to update subtree size after split/merge/insert/delete.** Results of `kth` will be incorrect.
7. **Creating a new node when the key already exists without defining a duplicate policy.** You must update the value, store a count, or use composite keys.
8. **Assuming random priorities cannot collide.** A finite priority domain always has collision potential; a tie-breaker is needed.
9. **Confusing expected O(log n) with worst-case O(log n).** A treap still has O(n) worst-case.
10. **Assuming the same seed always produces the same tree regardless of insertion order.** A sequential RNG assigns priorities in call order; to get the same key-priority pairs, you must fix the priority mapping per key.
11. **Using an RNG unsuitable for an adversary model.** An ordinary PRNG is not a cryptographic source.
12. **Forgetting the condition of split.** Left and right results must contain strictly `< key` and `>= key`, respectively.
13. **Forgetting the condition of merge.** Every key in the left tree must be smaller than every key in the right tree.
14. **Using recursion while ignoring the degenerate tree case.** Although expected height is log n, worst-case recursion depth is still O(n).
15. **Choosing a treap when strict worst-case guarantees are needed.** AVL or red-black trees are more suitable for that requirement.

## 13. Self-check

**Question 1.** Why can an ordinary BST degenerate?

**Answer:** Because its shape depends on insertion order; inserting sorted keys can turn the tree into a straight line.

**Question 2.** What does input shuffling randomize?

**Answer:** The order in which keys are inserted during the tree construction phase.

**Question 3.** What does a treap randomize?

**Answer:** Each key's priority; heap order by priority determines the parent-child shape.

**Question 4.** What are the two invariants of a treap?

**Answer:** BST order by key and heap order by priority.

**Question 5.** Why do independent priorities produce a shape distributed like a random BST?

**Answer:** The relative order of priorities is a random permutation; the node with the smallest priority in a key range becomes the root of that range, just like the root chosen from a random insertion order.

**Question 6.** For a fixed set of key-priority pairs, does the treap shape depend on insertion order?

**Answer:** No. The two orders—inorder by key and heap by priority—uniquely determine the Cartesian tree.

**Question 7.** If each insert draws the next priority from the RNG, does the same seed guarantee the same tree for two different insertion orders?

**Answer:** No. Which key receives which priority can change with the RNG call order; the distribution remains random if draws are independent.

**Question 8.** What condition do the two trees returned by `split(root, key)` satisfy?

**Answer:** The left tree contains all keys smaller than `key`; the right tree contains all keys greater than or equal to `key`.

**Question 9.** What precondition does `merge(left,right)` require?

**Answer:** Every key in the left tree must be smaller than every key in the right tree.

**Question 10.** Why can delete replace the deleted node with `merge(left,right)`?

**Answer:** The two subtrees satisfy the condition that left keys are smaller than right keys; merge selects roots by priority and preserves both invariants.

**Question 11.** Why is subtree size needed?

**Answer:** To count the keys in the left subtree and navigate to the element of rank k in O(log n) expected time.

**Question 12.** Does a treap have O(log n) worst-case?

**Answer:** No. Its height can be O(n), although the probability of a bad shape is small under a proper random priority model.

**Question 13.** Which part of the structure does a skip list randomize?

**Answer:** The height or number of levels at which each node appears.

**Question 14.** When should an AVL or red-black tree be used instead of a treap?

**Answer:** When an O(log n) worst-case guarantee is required and linear latency in a rare case cannot be tolerated.

## Key takeaways

- Input randomization changes the order in which data is fed in; structure randomization attaches random decisions to individual nodes or links.
- A treap maintains the BST invariant by key and the min-heap invariant by priority.
- Independent random priorities give the shape the distribution of a BST built from a random permutation.
- Given the same set of distinct key-priority pairs, the treap is unique and independent of insertion order.
- Split partitions by key; merge combines two trees with disjoint key ranges; insert and delete are built from these two operations.
- Subtree size supports rank-based element queries.
- A treap has O(log n) expected operations but O(n) worst-case; do not confuse expectation with an absolute guarantee.
- A skip list also randomizes its shape by choosing a random height for each node.
- If O(log n) worst-case is required, choose a deterministic balanced tree such as an AVL or red-black tree.
