# Treap Combines BST Key Order with Heap Priority Order

A **treap** is a data structure that combines two rules within a single binary search tree:

- By **key**, each node obeys the Binary Search Tree (BST) invariant: keys in the left subtree are smaller than the node's key, and keys in the right subtree are larger than the node's key.
- By **priority**, each node obeys the heap invariant: for a max-heap, a parent's priority is not smaller than its children's priorities.

Each node therefore has at least two important fields: `key` for ordered search and `priority` for determining tree shape. Priorities are typically generated randomly and independently of keys. As a result, when priorities are randomly distributed, the treap has an expected height of O(log n), so search, insert, and delete have O(log n) expected time.

A treap still has an O(n) worst case: if priorities happen to increase or decrease monotonically with key order, the tree can degenerate into a chain. This is an **expected** guarantee based on randomness assumptions, not a deterministic logarithmic worst-case bound like AVL or Red-Black Trees.

This lesson belongs to the **Randomized Structures** chapter of the data structures course. We will state the two invariants, understand the role of random priorities, build split/merge operations, implement search/insert/delete, and compare treaps with ordinary BSTs and heaps.

## Learning Objectives

After this lesson, you can:

- State the BST invariant by key and the heap invariant by priority.
- Explain why a node needs both a key and a priority.
- Describe how random priorities give a treap O(log n) expected height.
- Distinguish expected complexity from O(n) worst-case.
- Perform search, insert, and delete on a treap.
- Explain split and merge, including the input precondition of merge.
- Identify how to handle duplicate keys and colliding priorities.
- Implement a map-style treap in Python.
- Understand the impact of seeds, randomness sources, and priority predictability.
- Compare treaps with ordinary BSTs, AVL/Red-Black Trees, and binary heaps.

## 1. Why combine BST with heap?

A BST supports key-based search. If the tree is balanced, search can take O(log n), but an ordinary BST does not guarantee balance on its own. Inserting sorted keys can produce a skewed tree:

~~~text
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

Then height is O(n), and search/insert/delete can take O(n).

A heap keeps the highest-priority element at the root, yet an ordinary heap does not maintain a total order by key. We can read min/max quickly, but searching for an arbitrary key usually takes O(n).

A treap merges the two rules:

- BST uses `key` to determine search position.
- Heap uses `priority` to determine which node is placed higher.

If priorities are generated randomly and independently of keys, the tree tends not to skew along key order. We obtain a search structure with logarithmic expected performance without maintaining height/balance-factor fields like AVL.

## 2. Two invariants of a treap

Each node stores `key`, `priority`, `left`, and `right`. We use the **max-heap** convention: a parent's priority is greater than or equal to its children's priorities.

### BST invariant by key

For every node x:

- Every key in the left subtree of x is smaller than `key[x]`.
- Every key in the right subtree of x is larger than `key[x]`.

In this lesson, we assume keys are unique. Comparisons therefore use less-than and greater-than; equal keys are handled separately.

### Max-heap invariant by priority

For every parent-child edge:

\[
priority[parent]\ge priority[child].
\]

The node with the largest priority in the entire tree sits at the root. When priorities are unique, the treap structure is determined by the set of `(key, priority)` pairs: BST fixes key order, heap fixes priority order.

### Visualizing both invariants together

~~~text
                (key=40, priority=95)
                  /              \
      (key=20, priority=70)   (key=60, priority=80)
          /         \                  \
 (10, 30)         (30, 50)            (70, 15)
~~~

By key, left nodes are smaller and right nodes are larger than their parent. By priority, 95 is greater than 70 and 80; every parent node also has priority no smaller than its children.

A tree can satisfy BST while violating heap, or satisfy heap while violating BST. A valid treap must satisfy **both**.

## 3. What role do random priorities play?

When inserting a new key, we generate a random priority independently of the key and existing priorities. Priority carries no business meaning; it is a mechanism for determining tree shape.

Example keys in ascending order:

~~~text
key:       10   20   30   40   50
priority:  32   91   54   77   18
~~~

With a max-heap, key 20 has priority 91 and becomes the root. The remaining keys are arranged on the two sides according to BST while preserving heap order.

If priorities are independent and identically distributed from a continuous distribution (i.i.d.), the priority order corresponds to a random permutation with no ties. For a fixed set of keys, the treap shape has the same distribution as a BST built from a random insertion order. Expected height is O(log n), and expected search path length is also O(log n).

### Expectation is not a worst-case guarantee

An unfavorable sequence of priorities can produce a skewed tree:

~~~text
keys ascending, priorities also ascending:

10(p=10)
        \
        20(p=20)
                \
                30(p=30)
                        \
                        40(p=40)
~~~

The tree has height O(n). Thus:

- Search/insert/delete: O(log n) expected.
- Search/insert/delete: O(n) worst-case.
- Memory for n nodes: O(n).
- Recursive split/merge can reach depth O(n) in the worst case.

This is a key difference from AVL/Red-Black Trees, which maintain a logarithmic height bound in all valid cases.

## 4. Rotation rules to preserve both invariants

A treap can be implemented using **rotations** like a self-balancing BST.

With a max-heap:

- If a child node has a higher priority than its parent, rotate to move the child up.
- After rotation, BST order is preserved because rotation does not alter inorder sequence.
- Heap order is restored because the higher-priority node moves above.

### Right rotation

If the left child has a higher priority than the current node, rotate right:

~~~text
Before:                After:

       x                    y
      / \                  / \
     y   C                A   x
    / \                      / \
   A   B                    B   C
~~~

Subtree B moves to become the left subtree of x. The inorder sequence remains A, y, B, x, C.

### Left rotation

If the right child has a higher priority than the parent, rotate left:

~~~text
Before:                After:

   x                        y
  / \                      / \
 A   y                    x   C
    / \                  / \
   B   C                A   B
~~~

Subtree B moves to become the right subtree of x. The inorder sequence remains A, x, B, y, C.

### Alternative: split and merge

Treaps are also commonly implemented using two operations:

- `split(root, key)` divides a tree into two trees along a key boundary.
- `merge(left, right)` joins two trees that already have proper key ordering.

This approach keeps insert and delete concise and is also useful for range operations on keys.

## 5. Search: follow BST rules

Search does not need priority. We compare the target key against the key at each node:

- Equal: found.
- Smaller: go left.
- Larger: go right.

~~~python
def find_node(root, key):
    current = root

    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right

    return None
~~~

Priority only affects tree shape; it does not change the key-based search rule.

The cost is O(h), where h is the treap height: O(log n) expected and O(n) worst-case.

## 6. Split: dividing a tree at a key

By this lesson's convention, `split(root, key)` returns two trees:

- Left tree contains all keys **smaller than** `key`.
- Right tree contains all keys **greater than or equal to** `key`.

Both resulting trees must continue to satisfy BST and max-heap.

### Recursive idea

If `root` is empty, return two empty trees.

If `root.key < key`, `root` definitely belongs to the left tree. We split `root.right`; the left part of that recursive split is reattached as `root.right`.

If `root.key >= key`, `root` belongs to the right tree. We split `root.left`; the right part of that recursive split is reattached as `root.left`.

~~~python
def split(root, key):
    if root is None:
        return None, None

    if root.key < key:
        middle, right = split(root.right, key)
        root.right = middle
        return root, right

    left, middle = split(root.left, key)
    root.left = middle
    return left, root
~~~

### Example

Suppose the tree contains keys 10, 20, 30, 40, 50. Call `split(root, 30)`:

~~~text
Left tree: key < 30      Right tree: key >= 30

       20                      40
      /                       /  \
     10                      30   50
~~~

The diagram only illustrates the key sets; the exact shape also depends on priorities. Do not assume the roots of the two resulting trees are always 20 and 40.

### Postconditions of split

- Every key in the left tree is smaller than every key in the right tree.
- Both trees preserve the BST invariant.
- Both trees preserve the max-heap invariant.
- The original nodes are partitioned without loss or duplication.

The cost of split is O(h): O(log n) expected, O(n) worst-case.

## 7. Merge: joining two ordered trees

`merge(left, right)` joins two treaps when the condition holds:

\[
\forall x\in left,\ \forall y\in right:\quad key(x)<key(y).
\]

In other words, **every key in the left tree must be smaller than every key in the right tree**. You cannot arbitrarily merge two treaps with overlapping key ranges.

To preserve max-heap:

- If the left root's priority is greater than the right root's, the left root becomes the new root; recursively merge its right subtree with the right tree.
- If the right root's priority is greater than or equal, the right root becomes the new root; recursively merge the left tree with its left subtree.

~~~python
def merge(left, right):
    if left is None:
        return right
    if right is None:
        return left

    if left.priority > right.priority:
        left.right = merge(left.right, right)
        return left

    right.left = merge(left, right.left)
    return right
~~~

### Why does merge preserve BST?

Because every key in `left` is smaller than every key in `right`:

- If the left root is chosen, all keys in its left subtree remain smaller than it; `right` is merged into its right subtree.
- If the right root is chosen, all keys in `left` are smaller than the right root; `left` is merged into its left subtree.

### Why does merge preserve heap?

The root with higher priority is placed as the parent. The recursive call only merges the remaining subtrees; every root selection places the higher priority on top. Thus the max-heap invariant is maintained.

Merge cost is proportional to the paths through the two trees: `O(h_left + h_right)` is a straightforward bound; with a random treap, expected cost is O(log n) in total size. Worst-case can be O(n).

## 8. Insert: inserting a new key

There are two common ways:

1. Find the BST position and rotate the new node upward whenever its priority exceeds its parent's.
2. Create a new node, split the current tree by key, and merge the two sides with the new node.

This lesson uses the split/merge approach. Assuming unique keys:

1. Check whether the key already exists; if so, raise an error or update value according to policy.
2. Generate a random priority.
3. Create the new node.
4. `split(root, key)` into `left` and `right`.
5. Join `merge(merge(left, node), right)`.

Because the new key lies between the two ranges, the merge precondition holds.

~~~python
def insert(root, node):
    if find_node(root, node.key) is not None:
        raise KeyError("duplicate key")

    left, right = split(root, node.key)
    return merge(merge(left, node), right)
~~~

The new node's priority may be higher than the old root's. During merge, it rises to the required position while preserving both invariants.

Expected cost is O(log n), worst-case O(n). In the implementation above, duplicate check, split, and merge all follow paths of expected logarithmic height.

## 9. Delete: removing a key

When deleting a node with the target key:

- If not found, the tree is unchanged.
- If node x is found, join its left and right subtrees via `merge(x.left, x.right)`.
- If x is not yet reached, continue searching by BST rules and reattach the subtree after recursion.

~~~python
def erase(root, key):
    if root is None:
        return None

    if key < root.key:
        root.left = erase(root.left, key)
        return root

    if key > root.key:
        root.right = erase(root.right, key)
        return root

    return merge(root.left, root.right)
~~~

The two subtrees of a BST node always satisfy that all left keys are smaller than all right keys, so merge is valid. Merge chooses the new root by priority and maintains heap order.

Delete cost is O(log n) expected, O(n) worst-case.

## 10. Complete TreapMap implementation in Python

The code below stores key-value pairs with unique keys and natural key order. The treap uses a max-heap. Priority is a pair consisting of a 64-bit random integer and an incrementing counter; the second component breaks ties if two random integers collide.

~~~python
import random
from itertools import count


class TreapNode:
    def __init__(self, key, value, priority):
        self.key = key
        self.value = value
        self.priority = priority
        self.left = None
        self.right = None


def split(root, key):
    if root is None:
        return None, None

    if root.key < key:
        middle, right = split(root.right, key)
        root.right = middle
        return root, right

    left, middle = split(root.left, key)
    root.left = middle
    return left, root


def merge(left, right):
    if left is None:
        return right
    if right is None:
        return left

    if left.priority > right.priority:
        left.right = merge(left.right, right)
        return left

    right.left = merge(left, right.left)
    return right


def erase(root, key):
    if root is None:
        return None

    if key < root.key:
        root.left = erase(root.left, key)
        return root

    if key > root.key:
        root.right = erase(root.right, key)
        return root

    return merge(root.left, root.right)


class TreapMap:
    def __init__(self, seed=None):
        self.root = None
        self._rng = random.Random(seed)
        self._serial = count()

    def _new_priority(self):
        return (self._rng.getrandbits(64), next(self._serial))

    def get(self, key, default=None):
        node = self.root

        while node is not None:
            if key == node.key:
                return node.value
            if key < node.key:
                node = node.left
            else:
                node = node.right

        return default

    def __contains__(self, key):
        node = self.root

        while node is not None:
            if key == node.key:
                return True
            if key < node.key:
                node = node.left
            else:
                node = node.right

        return False

    def insert(self, key, value):
        if key in self:
            raise KeyError(f"duplicate key: {key!r}")

        node = TreapNode(key, value, self._new_priority())
        left, right = split(self.root, key)
        self.root = merge(merge(left, node), right)

    def delete(self, key):
        if key not in self:
            return False

        self.root = erase(self.root, key)
        return True

    def items(self):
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


treap = TreapMap(seed=42)
treap.insert(30, "thirty")
treap.insert(10, "ten")
treap.insert(20, "twenty")
treap.insert(40, "forty")
treap.insert(50, "fifty")

assert treap.get(20) == "twenty"
assert treap.get(99) is None
assert 30 in treap
assert 99 not in treap
assert [key for key, _ in treap.items()] == [10, 20, 30, 40, 50]

assert treap.delete(30) is True
assert treap.delete(30) is False
assert [key for key, _ in treap.items()] == [10, 20, 40, 50]
~~~

### Why use a seed?

`random.Random(seed)` lets the same seed generate the same priority sequence in the same Python environment, convenient for debugging and reproducing examples. With a fixed seed, the structure is still built from pseudorandom priorities, yet a fixed seed should not be treated as an unpredictable randomness source in applications requiring attack resistance.

### Limitations of the example

- Keys must support consistent order comparison.
- Each key appears only once; inserting a duplicate key raises `KeyError`.
- `value` can be any Python object.
- `items()` returns pairs in ascending key order.
- `split`/`merge` mutate node links in place; do not share a single node across independent trees.
- Recursion depth can reach O(n) in the worst case.

## 11. Split/merge and operations on key ranges

An advantage of treaps is that split and merge compose into more complex operations.

For example, to partition keys into three ranges:

- key < L
- L ≤ key < R
- key ≥ R

We can do:

~~~python
left, rest = split(root, L)
middle, right = split(rest, R)
~~~

Then process `middle` separately and join them back in proper order:

~~~python
root = merge(left, merge(middle, right))
~~~

The condition is that every key in `left` is smaller than `middle`, and every key in `middle` is smaller than `right`. If editing `middle` changes keys, range ordering must be ensured before merging.

Split/merge is useful for ordered sets/maps, slicing by key range, merging disjoint key sets, and sequence treap problems. With an implicit treap, order is based on element index rather than an explicit key; that is a different variant, not the `TreapMap` class above.

## 12. Inorder traversal and ordered queries

Because a treap preserves the BST invariant, inorder traversal always yields keys in ascending order:

1. Traverse left subtree.
2. Visit current node.
3. Traverse right subtree.

Priority does not affect inorder order. It only determines tree shape.

From here, a treap can be extended to support:

- Finding minimum/maximum element: walk all the way left/right, O(h).
- Finding predecessor/successor: O(h).
- Finding rank or k-th element: store subtree size at each node.
- Range sum/min queries over a key interval: store subtree aggregates and combine with split/merge or range queries.

When adding metadata such as `size`, every pointer change must recompute metadata on affected nodes. With split/merge, recompute after reattaching children. Forgetting this causes rank/select queries to return wrong results even while BST and heap remain valid.

## 13. Complexity analysis

Let n be the number of nodes and h be the treap height.

| Operation | Cost by height | Expected with random priorities | Worst-case |
|---|---:|---:|---:|
| Search | O(h) | O(log n) | O(n) |
| Insert | O(h) | O(log n) | O(n) |
| Delete | O(h) | O(log n) | O(n) |
| Split | O(h) | O(log n) | O(n) |
| Merge | O(h_left + h_right) | O(log n) | O(n) |
| Inorder traversal | O(n) | O(n) | O(n) |
| Memory for n nodes | O(n) | O(n) | O(n) |

Logarithmic expectation relies on priorities being independent, random, and not controlled by an adversary. If priorities are chosen based on keys or insertion order, the shape distribution may lose randomness.

### Comparing search counts

Search follows a single path from the root to the target node or an empty slot, costing O(h). Insert via split/merge traverses a constant number of paths of height O(h); delete finds the node and merges its two subtrees. When h is expected O(log n), these operations also have logarithmic expectation.

### Worst-case can still be linear

A treap is not a deterministically balanced structure. If priorities happen to form a monotonic order along keys, each node may have only one child. An operation then traverses O(n) nodes, with recursion depth O(n).

## 14. Treap vs. BST, AVL, Red-Black Tree, and heap

| Structure | Main rule | Key search | Insert/Delete | Height guarantee |
|---|---|---:|---:|---|
| Ordinary BST | Key order | O(h) | O(h) | None; worst-case O(n) |
| Treap | BST key + random heap priority | O(log n) expected | O(log n) expected | Logarithmic in expectation |
| AVL | BST + strict height balance | O(log n) worst-case | O(log n) worst-case | O(log n) |
| Red-Black Tree | BST + color rules | O(log n) worst-case | O(log n) worst-case | O(log n) |
| Binary heap | Heap order | O(n) for arbitrary key; min/max at root O(1) | Insert/extract O(log n) | O(log n), but does not support efficient key search |

Treaps are easy to implement via split/merge and typically have concise code. AVL/Red-Black Trees suit cases needing stable worst-case bounds. Binary heaps suit cases needing only the highest-priority element, not arbitrary key search.

## 15. Randomness, reproducibility, and safety

Expected treap performance depends on how priorities are generated:

- Priorities should be independent of keys.
- Do not assign priorities by key order or input data.
- If an adversary knows the seed and can choose keys/adversarial inputs based on priorities, randomness assumptions can be broken.
- Fixed seeds are useful for testing/debugging yet make results repeatable; do not use them as a security mechanism.
- If defense against adversarial inputs is needed, consider unpredictable priority sources or worst-case balanced structures such as AVL/Red-Black Trees.

With finite priorities like 64-bit integers, collisions can occur. The sample code adds a unique serial number to establish a total priority order. The serial only breaks ties; the main randomness still comes from the 64-bit part.

## 16. Common pitfalls

1. **Maintaining only the BST invariant:** the tree may have valid key order yet violate heap order.
2. **Maintaining only the heap invariant:** cannot search by key like a BST.
3. **Using min-heap logic in max-heap code:** comparison conditions are inverted; stick consistently to one convention.
4. **Generating priorities dependent on keys:** can systematically produce a skewed shape.
5. **Assuming treaps are always O(log n):** this is only expected; worst-case is O(n).
6. **Forgetting to handle duplicate keys:** need a policy to reject, update value, or store multiple values.
7. **Failing to define a tie-breaker when priorities collide:** heap order becomes ambiguous; use a serial or deterministic rule.
8. **Calling merge on two overlapping key ranges:** breaks the BST invariant.
9. **Splitting on the wrong side:** in this lesson, left is key < x and right is key ≥ x; apply the convention consistently everywhere.
10. **Merging in the wrong order:** merge only when every key in the left tree is smaller than every key in the right tree.
11. **Forgetting to reattach subtrees after split:** can lose nodes.
12. **Not merging the two children when deleting a node:** must merge the two subtrees to preserve heap order.
13. **Sharing nodes across two treaps:** split/merge mutate pointers in place and can corrupt both trees.
14. **Assuming inorder depends on priority:** inorder is always ascending by key.
15. **Forgetting to update subtree size when extending:** rank/select will return wrong results.
16. **Treating a fixed seed as security:** a seed reproduces results, it does not guarantee unpredictability.
17. **Ignoring worst-case recursion depth:** a skewed tree can exceed the recursion limit.
18. **Using a treap instead of a heap when only extract-min is needed:** a treap does more but incurs unnecessary overhead.

## 17. Self-check exercises

**Question 1.** Which two invariants define a treap? Which uses key, and which uses priority?

**Question 2.** In a max-heap treap, if a child node's priority is greater than its parent's, what must happen?

**Question 3.** Why should priority be independent of key?

**Question 4.** Does a treap guarantee O(log n) worst-case search? Explain.

**Question 5.** Which key ranges do the two trees returned by `split(root, x)` in this lesson contain?

**Question 6.** What is the mandatory precondition before calling `merge(left, right)`?

**Question 7.** Why does merge pick the root with the larger priority?

**Question 8.** When inserting a new key via split/merge, why does the new node land in the right heap position without manual rotations?

**Question 9.** When deleting node x, why is it valid to merge x's left and right subtrees?

**Question 10.** If priorities collide, how can a total heap order be determined?

**Question 11.** With priorities increasing monotonically with keys, what shape can the treap take?

**Question 12.** Compare treap and Red-Black Tree regarding height bounds.

**Question 13.** In what order does an inorder traversal of a treap return keys? Does priority change this order?

**Question 14.** To support finding the k-th element, what extra metadata must each node store?

### Suggested answers

1. BST order by key and heap order by priority.
2. Rotate or restructure so the higher-priority node sits above; with split/merge, selecting roots by priority accomplishes this automatically.
3. If priorities depend on keys, data can systematically produce an unfavorable priority order; independence yields a random shape distribution.
4. No. O(log n) is expected under independent random priorities; worst-case is O(n).
5. Left tree contains key < x; right tree contains key ≥ x.
6. Every key of `left` must be smaller than every key of `right`.
7. The root with larger priority must sit on top to preserve max-heap order.
8. Split creates two key ranges; merge chooses roots by priority and joins recursively, automatically preserving both BST and heap.
9. Every left key is smaller than x and every right key is larger than x; hence all left keys are smaller than all right keys, satisfying the merge condition.
10. Add a unique serial as a tie-breaker or specify a consistent priority comparison rule.
11. It can become a skewed chain of height O(n).
12. A treap has O(log n) expected height but O(n) worst-case; a Red-Black Tree guarantees O(log n) worst-case.
13. Ascending keys; priority only affects shape, not inorder sequence.
14. Store `subtree_size` at each node and update it after insert/delete/split/merge.

## Key takeaways

A treap combines **BST by key** with **max-heap by priority**. BST order enables key-based search; heap order determines which node sits higher. Random priorities generated independently of keys give the treap O(log n) expected height, though worst-case remains O(n).

`split(root, x)` partitions the tree into `key < x` and `key ≥ x`. `merge(left, right)` is only valid when every key on the left is smaller than every key on the right; the root with larger priority is chosen as the root to preserve heap order. Search follows BST; insert can split then merge; delete merges the two subtrees of the removed node.

Treaps suit ordered sets/maps requiring expected logarithmic operations and flexible split/merge. If strict worst-case bounds are needed, AVL or Red-Black Trees are more appropriate; if only extracting the highest-priority element is needed, a binary heap is usually simpler.
