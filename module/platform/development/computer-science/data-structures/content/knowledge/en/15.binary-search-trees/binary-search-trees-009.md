# Inorder Traversal to Retrieve Keys in Sorted Order

A **binary search tree (BST)** stores keys according to an ordering rule: keys smaller than a node lie in its left subtree, and keys greater lie in its right subtree. Thanks to this rule, **inorder traversal** — left, current node, right — produces keys in **non-decreasing order**. This is a direct way to extract sorted data from a BST without collecting all keys first and calling a sorting function.

This lesson belongs to the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will state the BST ordering invariant, prove why inorder yields sorted keys, implement traversal recursively and with an explicit stack, handle duplicate keys, traverse in descending order, query a range, and analyze cost in terms of tree height. These topics connect BSTs with **stacks, arrays, lists, hash tables, and heaps**: each structure has its own strengths, and a BST is especially useful when both key lookup and ordered traversal are needed.

## 1. Which Invariant Does a BST Use to Store Keys?

A **BST** is a rooted binary tree that satisfies the ordering rule across **entire subtrees**, not only between a node and its two direct children.

Under the convention of **not storing duplicate keys as separate nodes**, at every node x:

- Every key in the left subtree of x is **smaller than** x's key.
- Every key in the right subtree of x is **greater than** x's key.
- Both left and right subtrees must also satisfy the BST invariant themselves.

~~~text
              8
             / \
            3   10
           / \    \
          1   6    14
             / \   /
            4   7 13
~~~

This example is a BST because every key under node 8 on the left is smaller than 8, while everything on the right is greater than 8. Under node 3, key 1 lies on the left; 4, 6, 7 lie in the right subtree. Under node 10, keys 13 and 14 are both greater than 10; 13 lies to the left of 14.

**The global condition matters.** Checking only that the direct left child is smaller than the node and the direct right child is greater at each node is insufficient; a deep descendant can still lie on the wrong side of an ancestor.

### Duplicate-Key Convention

A BST needs a consistent convention for equal keys. This lesson uses the approach where **each distinct key has one node, and its occurrence count is stored in `count`**. Then:

\[
\forall k\in left(x): k<x.key,\qquad
\forall k\in right(x): k>x.key.
\]

`count` is a positive integer and does not affect the node's position in the tree. An alternative is routing equal keys to one side, provided the rule is preserved across `insert`, `search`, `delete`, and `validation`; otherwise, inorder results can become hard to control.

## 2. Inorder Traversal Is Left – Node – Right

**Inorder** processes a node in three steps:

1. Traverse the entire left subtree.
2. Visit the current node.
3. Traverse the entire right subtree.

For the BST above:

~~~text
              8
             / \
            3   10
           / \    \
          1   6    14
             / \   /
            4   7 13

Inorder:
1 → 3 → 4 → 6 → 7 → 8 → 10 → 13 → 14
~~~

We obtain an **ascending** sequence because every key in the left subtree is smaller than the node's key, and every key in the right subtree is greater than the node's key.

Three common traversal orders:

| Traversal type | Rule | On the example tree |
| --- | --- | --- |
| **Preorder** | Node → left → right | 8, 3, 1, 6, 4, 7, 10, 14, 13 |
| **Inorder** | Left → node → right | **1, 3, 4, 6, 7, 8, 10, 13, 14** |
| **Postorder** | Left → right → node | 1, 4, 7, 6, 3, 13, 14, 10, 8 |

Preorder is typically useful when processing a node before its subtrees; postorder fits bottom-up calculations from children to parent. **Inorder has special significance for BSTs** because it directly exploits the ordering invariant to emit sorted keys.

## 3. Why Is Inorder Traversal of a BST Always Sorted?

We prove this by induction on the number of nodes in the tree.

**Base case:** an empty tree has an empty inorder sequence; a single-node tree has a one-element sequence. Both are non-decreasing.

**Inductive step:** assume every smaller BST has a non-decreasing inorder sequence. Consider a node x:

- By the inductive hypothesis, the left subtree's inorder sequence is sorted.
- Every key on the left is **smaller than `x.key`**.
- Node x is emitted after the entire left sequence.
- Every key on the right is **greater than `x.key`**.
- By the inductive hypothesis, the right subtree's inorder sequence is also sorted.

Combining the three parts:

\[
inorder(x)=inorder(x.left)\;+\;[x.key]\;+\;inorder(x.right)
\]

yields a strictly increasing sequence when keys are distinct. When storing occurrences via `count`, repeating the key at the node produces a **non-decreasing** sequence.

**Conclusion:** the sorted order of the output does not come from the traversal sorting keys, but from the **BST invariant**. If the structure violates the invariant, inorder still runs yet has no guarantee of returning sorted keys.

## 4. Building a Small BST to Observe Results

The example below stores each distinct key once and counts occurrences with `count`. The comparison rule assumes keys have a **stable total order**; integers and homogeneous strings satisfy this assumption.

~~~python
class BSTNode:
    def __init__(self, key):
        self.key = key
        self.count = 1
        self.left = None
        self.right = None


def bst_insert(root, key):
    if root is None:
        return BSTNode(key)

    current = root
    while True:
        if key < current.key:
            if current.left is None:
                current.left = BSTNode(key)
                return root
            current = current.left
        elif current.key < key:
            if current.right is None:
                current.right = BSTNode(key)
                return root
            current = current.right
        else:
            # Two keys are equivalent under the ordering relation.
            current.count += 1
            return root


def build_bst(values):
    root = None
    for value in values:
        root = bst_insert(root, value)
    return root


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
~~~

**Why use two less-than comparisons?** If both `key < current.key` and `current.key < key` are false, under this example's ordering contract the two keys are treated as equivalent. This works even for types that only define `<`; however, the key type must still obey a consistent ordering relation. Do not insert `NaN` or keys with inconsistent comparisons into a BST without normalizing them first.

We can track both distinct node count and total occurrence count:

~~~python
root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13, 6, 6])

# 9 distinct keys, 11 occurrences.
assert root.key == 8
assert root.left.right.count == 3
~~~

**Distinguishing `count` and node count:** with this representation, one million occurrences of key 6 still use **one node** with `count = 1,000,000`. Emitting every occurrence produces one million items; emitting distinct keys emits 6 only once.

## 5. Recursive Inorder: The Most Direct Implementation

The recursive version expresses the definition verbatim:

~~~python
def inorder_recursive(root):
    result = []

    def visit(node):
        if node is None:
            return
        visit(node.left)
        result.extend([node.key] * node.count)
        visit(node.right)

    visit(root)
    return result


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert inorder_recursive(root) == [
    1, 3, 4, 6, 7, 8, 10, 13, 14
]
assert inorder_recursive(None) == []
~~~

The call `visit(node.left)` finishes before recording `node.key`; `visit(node.right)` runs only afterward. That exact sequence of three statements produces **left – node – right**.

**Limitation:** each call keeps a frame on the call stack. If a BST skews into a chain of d nodes, call depth can be O(d), causing runtimes with recursion limits to error or overflow the stack. When tree depth is uncontrolled, an iterative version manages the stack explicitly.

## 6. Non-Recursive Inorder Using an Explicit Stack

We simulate the backtracking state of recursion:

- `current` is the node currently descending.
- `stack` stores ancestors waiting to be visited.
- When there is no left child left to descend into, pop the nearest ancestor, visit it, then switch to its right subtree.

~~~text
              8
             / \
            3   10
           / \    \
          1   6    14
             / \   /
            4   7 13

Descend left: push 8, 3, 1
current = None

Pop 1  -> visit 1
Pop 3  -> visit 3, switch to right subtree 6
Descend left of 6: push 6, 4
Pop 4  -> visit 4
Pop 6  -> visit 6, switch to 7
...
~~~

### Python Code

~~~python
def inorder_iterative(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        # Save all ancestors while walking down the left branch.
        while current is not None:
            stack.append(current)
            current = current.left

        # No left child left: return to the nearest ancestor.
        current = stack.pop()
        result.extend([current.key] * current.count)

        # After visiting the node, process its right subtree.
        current = current.right

    return result


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert inorder_iterative(root) == [
    1, 3, 4, 6, 7, 8, 10, 13, 14
]
assert inorder_iterative(None) == []
~~~

**The outer loop condition must be `current is not None or stack`.** When `current` becomes `None`, ancestors still remain in `stack` waiting to be popped and visited. Looping only while `current` is non-None would stop immediately upon hitting the bottom of the leftmost branch and skip everything else.

## 7. Stack Invariant in Inorder Traversal

Before each iteration of the outer loop:

1. All keys already appended to `result` have been visited in valid inorder order.
2. Every node on `stack` is an ancestor pushed while descending a left branch that **has not yet been visited**.
3. The top of `stack` is the nearest ancestor to return to once the current left branch finishes.
4. `current` is the root of the next subtree to descend into; if `current` is `None`, we must pop from `stack`.

When popping node x, x's left subtree is already complete. Thus it is safe to visit x. Afterward we move to `x.right`; the entire right subtree will be processed before returning to higher ancestors.

### How Many Times Is Each Node Pushed and Popped?

For a valid tree:

- Each node is pushed **once** when descending down a left branch.
- Each node is popped **once** to be visited.
- Each left/right link is inspected a constant number of times.

Hence, full tree traversal takes **O(d)** time where d is the number of distinct nodes. If each node emits `count` copies, generating the full output also accounts for total occurrences **N = Σ count**.

The stack holds a path of ancestors, so auxiliary space is **O(h)** where h is height measured in nodes. The `result` list takes an extra O(N) if all occurrences are materialized.

## 8. Lazy Key Generation with a Generator

We do not always need to build a list of all keys. To read sequentially, we can yield keys one at a time:

~~~python
def iter_inorder(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        for _ in range(current.count):
            yield current.key
        current = current.right


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13, 6, 6])
assert list(iter_inorder(root)) == [
    1, 3, 4, 6, 6, 6, 7, 8, 10, 13, 14
]
~~~

Generators offer several advantages:

- Do not pre-allocate an O(N) array containing every result.
- Can stop immediately once enough keys have been read.
- Can feed directly into filters, file writers, streams, or aggregations.

For a full pass, time remains O(d + N) when emitting every occurrence. Auxiliary stack space is O(h); output data can be processed incrementally instead of held entirely in RAM.

**Note on tree mutation:** if the tree is modified via insert/delete while the generator is paused at `yield`, results may reflect a mix of before and after states. If a stable iterator is required, prohibit mutations during traversal or use versioning/snapshots.

## 9. Duplicate Keys: Emit Once or Repeat by Count?

For a tree implemented with the `count` convention, there are two distinct needs:

- **Distinct keys in order:** emit each node once.
- **All occurrences in order:** repeat each key `count` times.

~~~python
def iter_distinct_inorder(root):
    stack = []
    current = root
    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left
        current = stack.pop()
        yield current.key
        current = current.right


root = build_bst([5, 2, 8, 5, 5, 2])

assert list(iter_distinct_inorder(root)) == [2, 5, 8]
assert list(iter_inorder(root)) == [2, 2, 5, 5, 5, 8]
~~~

If duplicate keys are stored as **separate nodes**, inorder can still be non-decreasing, yet you must specify whether equal keys go left or right. Then all `insert`/`search`/`delete` and `validation` operations must follow that exact convention; never change the policy halfway through.

**Do not use a `set` to deduplicate after traversal when occurrence counts matter.** A set destroys multiplicities; if only distinct keys are wanted, `iter_distinct_inorder` already handles it without allocating an extra set.

## 10. Reverse Traversal: Retrieving Keys in Descending Order

Swapping the two subtrees to **right – node – left** yields keys in **non-increasing** order. This is commonly called **reverse inorder**:

~~~python
def iter_reverse_inorder(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.right

        current = stack.pop()
        for _ in range(current.count):
            yield current.key
        current = current.left


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert list(iter_reverse_inorder(root)) == [
    14, 13, 10, 8, 7, 6, 4, 3, 1
]
~~~

There is no need to sort or reverse an ascending result. The BST structure allows direct reverse traversal. With a generator, you can retrieve the **k largest keys** by reading the first k elements from reverse inorder.

## 11. Querying a Key Range Using Pruned Inorder

Suppose we need keys in the closed interval **[low, high]**. Traversing the entire BST and filtering works, yet visits many irrelevant branches.

Thanks to the BST invariant:

- If `node.key < low`, the entire left subtree is even smaller than `node`, so it is guaranteed **outside the range**. Skip left, go right.
- If `node.key > high`, the entire right subtree is even greater than `node`, so it is **outside the range**. Once left has been processed and this node is reached in inorder, we can terminate.
- If `low <= node.key <= high`, emit the key and continue to the right subtree; subsequent keys remain ordered.

~~~python
def iter_range(root, low, high):
    if high < low:
        return

    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            if current.key < low:
                # Everything left of current is guaranteed smaller than low.
                current = current.right
            else:
                stack.append(current)
                current = current.left

        if not stack:
            break

        current = stack.pop()
        if high < current.key:
            # Inorder has reached a key past high; later keys are even larger.
            break

        for _ in range(current.count):
            yield current.key
        current = current.right


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert list(iter_range(root, 4, 10)) == [4, 6, 7, 8, 10]
assert list(iter_range(root, 11, 12)) == []
assert list(iter_range(root, 9, 3)) == []
~~~

With height h and q **distinct-key nodes** inside the range, the pruned traversal typically takes **O(h + q)** time; if all copies are emitted, add the number of emitted copies. Stack space is O(h). In a skewed tree, h can be O(d), so worst-case range query remains O(d + q).

**This is a key advantage of BSTs over heaps:** heaps extract the highest-priority item fast, yet do not maintain full key order to prune a range the same way.

## 12. Getting Minimum, Maximum, and k-th Element

### Minimum/Maximum Keys

In a BST:

- **Minimum** is the leftmost node.
- **Maximum** is the rightmost node.

~~~python
def min_node(root):
    if root is None:
        return None
    current = root
    while current.left is not None:
        current = current.left
    return current


def max_node(root):
    if root is None:
        return None
    current = root
    while current.right is not None:
        current = current.right
    return current


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert min_node(root).key == 1
assert max_node(root).key == 14
~~~

Both operations follow a single path from the root downward, taking O(h) time and O(1) auxiliary space.

### k-th Smallest Element

If `count` stores occurrence counts, specify whether k counts **occurrences** or **distinct keys**. A simple version reads k items from the iterator:

~~~python
def kth_smallest(root, k):
    if k <= 0:
        raise ValueError("k must start from 1")
    for index, key in enumerate(iter_inorder(root), start=1):
        if index == k:
            return key
    raise IndexError("k exceeds total number of occurrences")


def kth_distinct_smallest(root, k):
    if k <= 0:
        raise ValueError("k must start from 1")
    for index, key in enumerate(iter_distinct_inorder(root), start=1):
        if index == k:
            return key
    raise IndexError("k exceeds number of distinct keys")


root = build_bst([5, 2, 8, 5, 5, 2])
assert kth_smallest(root, 1) == 2
assert kth_smallest(root, 4) == 5
assert kth_distinct_smallest(root, 3) == 8
~~~

Cost is **O(h + k)** in the lazy traversal model, since we must walk up to the k-th item; if k is large, this approaches O(d + N). If k-th queries are frequent, you can **augment each node with `subtree_size`** and update it on insert/delete/rotation. Comparing k against the left subtree size then lets you descend a single path in O(h), at the expense of maintaining that metadata on every mutation.

## 13. Inorder as a Sorted Key Stream

Because inorder produces non-decreasing keys, a BST can act as a **sorted data source**:

- Stream keys sequentially to a file or network stream.
- Produce an ascending list without calling sort.
- Find the k-th element by reading the first k items.
- Find keys in a range via pruning.
- Compare two BSTs by advancing two iterators in lockstep.
- Merge two sorted key streams using the two-pointer technique.

### Comparing Two BSTs for Identical Key Multisets

~~~python
def same_multiset_bst(a, b):
    left = iter_inorder(a)
    right = iter_inorder(b)

    sentinel = object()
    while True:
        x = next(left, sentinel)
        y = next(right, sentinel)
        if x is sentinel or y is sentinel:
            return x is sentinel and y is sentinel
        if x != y:
            return False


first = build_bst([8, 3, 10, 1, 6])
second = build_bst([6, 1, 10, 8, 3])
third = build_bst([8, 3, 10, 1, 6, 6])

assert same_multiset_bst(first, second)
assert not same_multiset_bst(first, third)
~~~

Two BSTs with different shapes yet identical inorder sequences hold the same **key multiset** in order. There is no need to convert either to a list; each iterator only needs an O(h) stack and can stop as soon as a mismatch appears.

### Merging Two Ascending Streams

Given two BSTs A and B, we can pull ascending results from both and merge them with two pointers in **O(nA + nB)** time. This is the exact merge step from merge sort, using two inorder iterators as sources instead of pre-existing arrays.

If processing in a single pass, there is no need to store both O(nA+nB) arrays; you can read lazily and emit elements one by one.

## 14. Complexity Analysis by Node Count and Height

Let:

- **d:** number of distinct keys, matching BST node count under the `count` approach.
- **N:** total number of occurrences, \(N=\sum count\).
- **h:** height measured in nodes.

| Task | Time | Auxiliary space |
| --- | --- | --- |
| Inorder distinct nodes only | O(d) | O(h) stack |
| Inorder emitting all occurrences | O(d + N) | O(h) stack, excluding output |
| Inorder building list of all occurrences | O(d + N) | O(h + N) |
| Reverse inorder | O(d + N) if emitting all copies | O(h) |
| Min/max | O(h) | O(1) |
| Range query, q matching distinct keys | Typically O(h + q), plus emitted copies | O(h) |
| Find k-th smallest via iterator | O(h + k) counting pops/yields | O(h) |

**Why not write O(log d) for every query?** A BST does not self-balance automatically. For balanced trees, h = O(log d), yet for skewed trees, h = O(d). Full-tree inorder itself must always visit every distinct node, so its time is O(d), not O(log d).

## 15. BST Shape Determines Stack Memory Cost

### Reasonably Balanced Tree

~~~text
              8
           /     \
          4       12
         / \     /  \
        2   6   10  14
       / \ / \  / \ / \
      1  3 5 7 9 11 13 15
~~~

Height h = O(log d). Descending the left branch keeps at most one ancestor path on the stack, so inorder auxiliary space is O(log d).

### Left-Skewed Chain Tree

~~~text
          5
         /
        4
       /
      3
     /
    2
   /
  1
~~~

Height h = d. The algorithm must push nearly the entire path before popping the first node, so the stack can reach O(d).

### Right-Skewed Chain Tree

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

The inorder stack may hold only a few nodes at a time because each node has no left subtree; the general O(h) bound still holds. Traversal time remains O(d).

**Conclusion:** non-recursive inorder avoids language call-stack limits, yet does not turn a skewed BST into a balanced tree. For stable search/insert/delete performance, consider **AVL, Red–Black Trees**, or structures with height guarantees.

## 16. Comparison Rules and Key Data

Inorder guarantees sorted output only if all key comparisons are consistent. A BST needs a **total ordering relation** or a comparison contract strong enough to determine left branch, right branch, and equivalence.

### Keys Must Be Mutually Comparable

In Python:

~~~python
assert 3 < 8
assert "apple" < "pear"
~~~

However, do not arbitrarily mix numbers and strings:

~~~python
# 3 < "apple"  # TypeError in Python 3
~~~

If keys are objects, provide a consistent comparison rule, such as comparing by a unique ID field.

### NaN and Inconsistent Ordering

The value `float("nan")` has `<`, `>`, and `==` comparisons that violate normal ordering. In the `insert` code of Section 4, both `<` checks evaluate to false and `NaN` is mistakenly treated as an equivalent key. Hence **do not insert `NaN` into a BST like this example** without defining normalization or a `NaN`-aware comparator.

### Mutating Keys After Insertion

If a key is a mutable object and a field involved in comparisons changes after insertion, the node can end up in the wrong branch. Inorder then no longer guarantees sorted output. Safe practices:

- Use immutable keys.
- Or delete the node by the old key and reinsert it with the new key.
- Never mutate the comparison field of a node while it belongs to a BST.

## 17. Inorder vs. Other Data Structures

| Structure | Minimum element | Full ordered traversal | Main strength |
| --- | --- | --- | --- |
| **Plain BST** | O(h) | O(d), via inorder | Simple, supports order if invariant holds |
| **Self-balancing BST** | O(log d) | O(d) | Controlled height |
| **Sorted array** | O(1) at array start | O(d) | Fast sequential scan, binary search |
| **Sorted linked list** | O(1) if head tracked | O(d) | Convenient insert at known position, slow search |
| **Hash map/set** | No general ordered min | No semantic key order guaranteed | Expected O(1) key lookup |
| **Heap** | O(1) for min-heap at root | Does not emit full sorted order by simple traversal | Fast priority min/max extraction |

**A heap does not replace a BST when all keys must be traversed in ascending order.** Repeatedly popping from a min-heap produces an ascending sequence, yet each pop costs O(log d) for O(d log d) total, and mutates the heap. Inorder on a BST preserves the structure and costs O(d).

Conversely, a plain BST does not replace a hash map when only exact key lookup is needed without ordering; a hash map offers expected O(1) operations, whereas a BST depends on h.

## 18. Does Ascending Traversal Mutate the BST?

**No.** Inorder only reads links and values. The stack is allocated separately for the traversal pass; when finished, the tree structure is unchanged.

~~~python
root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])

before = {
    "root": root,
    "left": root.left,
    "right": root.right,
    "left_key": root.left.key,
}

result = list(iter_inorder(root))

assert result == [1, 3, 4, 6, 7, 8, 10, 13, 14]
assert root is before["root"]
assert root.left is before["left"]
assert root.right is before["right"]
assert root.left.key == before["left_key"]
~~~

This differs from mutating transforms like mirror or rotation: those alter links and can break the BST invariant if done carelessly. An inorder iterator should be viewed strictly as **reading the current structure**.

### What If Insert/Delete Happens During Traversal?

A stack-based iterator caches certain ancestors. If the structure changes while it is active:

- A newly inserted node may lie in a branch the iterator has already passed.
- A pending node may be removed from the tree.
- A rotation may alter the links the iterator relies on.

Do not assume an iterator automatically reflects a consistent snapshot. Specify **no tree mutations during traversal**, lock the structure, use snapshots, or use version-checked iterators by design.

## 19. Testing Inorder Results and Common Mistakes

### Testing Examples and Edge Cases

~~~python
# Empty tree.
assert list(iter_inorder(None)) == []

# Single node.
single = BSTNode(42)
assert list(iter_inorder(single)) == [42]

# Left branch only.
left_chain = build_bst([5, 4, 3, 2, 1])
assert list(iter_inorder(left_chain)) == [1, 2, 3, 4, 5]

# Right branch only.
right_chain = build_bst([1, 2, 3, 4, 5])
assert list(iter_inorder(right_chain)) == [1, 2, 3, 4, 5]

# Duplicate keys counted in one node.
duplicates = build_bst([5, 5, 2, 5, 8, 2])
assert list(iter_inorder(duplicates)) == [2, 2, 5, 5, 5, 8]
assert list(iter_distinct_inorder(duplicates)) == [2, 5, 8]
~~~

### Checking the Non-Decreasing Property

For a valid BST, the inorder sequence must satisfy:

\[
\forall i>0:\quad result[i-1]\le result[i].
\]

This can be checked in a streaming fashion without storing the full sequence:

~~~python
def is_nondecreasing_inorder(root):
    sentinel = object()
    previous = sentinel

    for key in iter_inorder(root):
        if previous is not sentinel and key < previous:
            return False
        previous = key
    return True
~~~

This check catches certain ordering bugs, yet **does not replace structural tree validation**. If links form a cycle, the generator may never terminate; if a node is shared, a value may be emitted multiple times. Before checking ordering on untrusted data, verify it is a finite tree or use graph traversal with a `visited` set.

### Common Mistakes Table

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Thinking inorder of any binary tree is ascending | Wrong conclusions on non-BSTs | Verify BST invariant |
| Checking only direct children | Misses descendants on the wrong side of an ancestor | Enforce invariant across entire subtrees |
| Visiting node before going left | Produces preorder-like or unsorted output | Follow left → node → right |
| Stopping loop when `current` is None | Skips ancestors waiting on the stack | Loop while `current` or `stack` |
| Pushing in wrong order when changing stack style | Alters traversal order | Analyze LIFO and push/pop order |
| Forgetting `count` with duplicate keys | Loses occurrence counts | Distinguish distinct keys from total multiplicity |
| Using a `set` to deduplicate | Loses multiplicity and potentially order | Use `count` or a distinct generator |
| Assuming BST is always balanced | Underestimates O(h) as O(log d) | Account for the h = d case |
| Unnecessarily calling `sort` after inorder | Wastes time and memory | Use the inorder stream directly |
| Mutating the tree while generator is running | Iterator may skip or repeat nodes | Use snapshot/lock/version |
| Using keys without a consistent ordering | Nodes land in wrong branches, inorder breaks | Standardize comparator/keys |
| Using inorder for a range by traversing all branches | Unnecessary work | Prune using `low`/`high` |

## 20. Application Workflow and Self-Check Questions

When extracting ordered keys from a BST:

1. **Verify structure:** the data is genuinely a rooted tree, with no cycles or unintended shared nodes.
2. **Verify BST invariant:** left keys smaller, right keys greater under one global comparison rule.
3. **Lock down duplicate convention:** one node with `count`, or multiple nodes with a one-sided equality rule.
4. **Choose traversal style:** recursive for small trees, explicit stack for deep trees, generator for lazy reading.
5. **Choose direction:** left–node–right for ascending; right–node–left for descending.
6. **Prune if bounded:** skip subtrees guaranteed outside `[low, high]`.
7. **Analyze cost:** distinct nodes d, occurrences N, height h, and output memory.
8. **Keep traversal stable:** do not mutate links while an iterator is active, unless snapshot/versioning is defined.

### Self-Check Questions

1. How does the BST invariant differ from only requiring left child < node and right child > node directly?
2. For the tree in Section 1, write the preorder, inorder, and postorder sequences. Which one is ascending?
3. Prove by induction that inorder traversal of a BST with distinct keys returns keys in ascending order.
4. Why does inorder on an arbitrary binary tree not guarantee sorted keys?
5. In the iterative algorithm, what are the roles of `current` and `stack`?
6. Why must the loop condition be `current` not None or `stack` non-empty?
7. For a skewed tree with d nodes, can the inorder stack need O(d) memory? Why?
8. Distinguish `iter_inorder` and `iter_distinct_inorder` when a node has `count > 1`.
9. How do you change inorder into reverse inorder to retrieve descending keys?
10. Why can a `[low, high]` range query skip the left subtree when `node.key < low`?
11. To find the k-th smallest element faster across many queries, what metadata should be added to each node?
12. Why does a heap not allow traversing all keys in ascending order merely by walking links?
13. What can happen if an insert, delete, or tree rotation occurs while an inorder generator is paused?
14. Why must distinct keys d be distinguished from total occurrences N when analyzing time complexity?

**Takeaway:** A BST maintains keys under the invariant **all left keys are smaller than the node, all right keys are greater**. Consequently, **inorder (left – node – right)** returns keys in non-decreasing order; **reverse inorder** returns them in non-increasing order. An explicit-stack implementation visits each node once in **O(d) time and O(h) auxiliary space**; emitting all copies adds cost proportional to N. Ordered output holds only when the BST and comparison rule are kept consistent — it is the structure's invariant, not the traversal itself, that creates the order.
