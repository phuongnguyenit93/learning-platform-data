# Pairing Heaps and Combining Subtrees

A binary heap stores elements in a complete binary tree and uses array indices to locate parents and children. A **pairing heap** is also a priority heap, yet it uses a multiway tree: a node can have any number of children, completeness is not required, and nodes do not need to be packed into an array. When combining two heaps, we simply compare the two roots and attach the root with the larger key as a child of the root with the smaller key (for a min-heap). This local operation is called **link** or **meld two trees**.

The distinguishing feature of a pairing heap is how subtrees are handled when deleting the minimum element. After removing the root, its subtrees are paired in two passes: pair adjacent trees from left to right, then merge the resulting trees from right to left. This pairing strategy produces a valid heap and underpins the structure's practical performance.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson explains the multiway tree representation, link/meld operations, the two-pass pairing procedure, priority queue operations, complexity, and invariant checking.

## 1. What Is a Pairing Heap?

A pairing heap is a **heap-ordered multiway tree**: a rooted tree where any node can have an arbitrary number of children and every parent–child edge obeys priority order.

This lesson uses a **min-pairing heap**:

- The root holds the smallest element.
- For every node v and each direct child c of v, the key of v is less than or equal to the key of c.
- This relation implies the root's key is less than or equal to every descendant's key.
- There is no maximum child count, fixed per-level node count, or completeness requirement.

Example:

~~~text
                 3
              /  |  \
             8   6   5
            / \      |
           12  10    14
~~~

Root 3 is the smallest element. Children 8, 6, 5 are all no smaller than 3. Node 8 can have children 12 and 10; node 5 has child 14. Not every node needs two children, and levels do not need to fill from left to right.

A **max-pairing heap** uses the symmetric rule: parent is greater than or equal to child and the root is the largest element. Examples in this lesson use min-heaps for consistency.

### 1.1. How Does a Pairing Heap Differ from a Binary Heap?

| Property | Binary Heap | Pairing Heap |
| --- | --- | --- |
| Shape | Complete binary tree | Multiway tree, self-adjusting shape |
| Common representation | Array | Nodes and child/sibling links |
| Child count | At most 2 | No fixed limit |
| Priority invariant | Parent <= child (min-heap) | Parent <= every direct child |
| Meld two heaps | Not naturally O(1) for two separate arrays | One link of two roots, O(1) |
| Delete-min | Replace root with last element then sift-down | Combine root's subtrees in two passes |

A binary heap is usually the simpler, more memory-compact, and more efficient choice for a single priority queue. A pairing heap is useful when an application needs **frequent melding** or a tree structure capable of cutting and linking subtrees.

## 2. First-Child and Next-Sibling Tree Representation

One way to represent a pairing heap is for each node to store:

- **key**: priority key.
- **child**: first child.
- **next**: next sibling.
- **parent**: parent node.
- **prev**: previous sibling; for the first child, **prev** points to the parent.

**parent** and **prev** support cutting a node from a child list in O(1). Some implementations omit some of these pointers and must search for the node before cutting; actual `decrease_key` cost can then differ.

Example tree:

~~~text
                 3
              /  |  \
             8   6   5
            / \      |
           12  10    14
~~~

Linked representation:

~~~text
3.child  -> 8
8.next   -> 6
6.next   -> 5

8.child  -> 12
12.next  -> 10

5.child  -> 14
~~~

Children sharing a parent form a sibling list. **child** points to the head of the list; **next** advances to the next sibling.

### 2.1. prev Pointer Convention

In the representation used in the Python example:

- If x is the first child of p, **x.prev is p**.
- If x has a preceding sibling s, **x.prev is s**.
- If x is the heap root, **x.parent**, **x.prev**, and **x.next** are all None.

This convention lets us detach x from its child list without scanning from the head of the list to locate the preceding sibling.

### 2.2. Link Invariants

For every non-root node:

- **node.parent** must point to the actual parent.
- If **node.prev is node.parent**, the node must be the first child and **node.parent.child is node**.
- If **node.prev** is a preceding sibling, **node.prev.next is node**.
- If **node.next** exists, **node.next.prev is node**.
- No cycles exist in sibling lists or child links.

These pointers are structural metadata. Updating only **child** and **next** while forgetting **parent/prev** may leave heap-order intact during downward scans, yet cutting nodes will corrupt the tree.

## 3. Link Operation: Merging Two Pairing Heaps

Given two min-pairing heaps with roots a and b:

1. Compare **a.key** and **b.key**.
2. The root with the smaller key becomes the new root.
3. The other root is attached as the **first child** of the new root.
4. The winning root's existing children shift one spot rightward in the sibling list.

If `a.key <= b.key`:

~~~text
Before:                  After link:

       a                       a
      / \                    / | \
     A   ...                b  A  ...
                           / \
                          B   ...

       b
      / \
     B   ...
~~~

Subtree B of b stays attached to b; the entire tree b becomes a subtree of a. No per-node migration inside B is needed.

Pseudocode:

~~~text
link(a, b):
    if a is empty: return b
    if b is empty: return a

    if b.key < a.key:
        swap a and b

    b.parent = a
    b.prev = a
    b.next = a.child

    if a.child exists:
        a.child.prev = b

    a.child = b
    return a
~~~

After linking, root a has a key no greater than b and a's old children. Because b was already a heap, no descendant of b is smaller than b; hence none is smaller than a. Heap-order is preserved.

### 3.1. Link Cost

A single link compares two roots and updates a few pointers. The number of steps does not depend on node counts in A, B, or any subtrees:

\[
T_{\text{link}}=O(1).
\]

Auxiliary space is O(1). This is the foundational operation of a pairing heap.

## 4. Meld: Merging Two Heaps into One

**meld(H1, H2)** combines two independent heaps into one heap containing the union of their elements. In a pairing heap, meld is simply linking the two roots:

~~~text
H1:          4                 H2:          7
            / \                            / \
           9  12                          8  11

After meld:

              4
            / | \
           7  9  12
          / \
         8  11
~~~

Root 4 wins because 4 < 7; the tree rooted at 7 becomes the first child of 4. Heap-order remains valid.

### 4.1. Meld Often Has Destructive Semantics

In many APIs, meld **consumes** H2: after merging, H2 becomes an empty heap to prevent two wrappers from sharing ownership of a single tree and mutating pointers concurrently.

The contract should state clearly:

- H1 after meld contains all elements from H1 and H2.
- H2 is reset to empty.
- H2 must not continue to be used as an independent heap.
- Both input heaps must be disjoint, sharing no nodes.

If an implementation uses persistent structures or different ownership, semantics can vary; examples in this lesson use destructive meld.

## 5. Insert and Find-Min

### 5.1. Insert

Inserting a new key creates a single node. A single node is trivially a valid pairing heap. We simply meld it with the current heap:

~~~text
insert(H, x):
    node = Node(x)
    H.root = link(H.root, node)
    return node
~~~

In a min-heap, if x is smaller than the current root, x becomes the new root; otherwise x becomes the first child of the old root.

An insert performs one link, costing O(1) actual pointer operations.

### 5.2. Find-Min

By the heap-order invariant, the root holds the smallest element:

~~~text
find_min(H):
    if H is empty: raise error or return EMPTY
    return H.root.key
~~~

It only reads the root, taking O(1) worst-case time.

### 5.3. Example

Heap currently has root 5. Insert 2:

~~~text
Before:             After insert(2):

       5                    2
      / \                  /
     8   7                5
~~~

Node 2 wins when linking with root 5; the old tree rooted at 5 becomes a child of 2. The structure still satisfies min-heap order.

## 6. Delete-Min: Removing the Root and Merging Subtrees

The root is the smallest element, so `delete_min` returns the root and must merge its subtrees into a new heap.

Suppose the root has subtrees in order:

~~~text
                  2
             /    |    |    \
            A     B    C     D
~~~

After deleting 2, we have four independent pairing heaps A, B, C, and D. We cannot arbitrarily drop three subtrees or keep only one; all must be melded to preserve the set of elements.

A standard pairing heap uses **two-pass pairing**.

## 7. Two-Pass Pairing

Suppose the deleted root has subtrees rooted at a, b, c, d, e.

### 7.1. Pass One: Pair Adjacent Trees Left to Right

Pair `(a,b)`, then `(c,d)`; if the subtree count is odd, the final tree e is left untouched:

~~~text
Initial list:
a   b   c   d   e

Pass one:
link(a,b) = p1
link(c,d) = p2
e kept as is

Result:
p1   p2   e
~~~

Each pair forms a valid pairing heap.

### 7.2. Pass Two: Merge Results Right to Left

Start from the right:

1. Link p2 with e.
2. Link p1 with the resulting tree.

~~~text
Pass two:
p3 = link(p2, e)
new_root = link(p1, p3)
~~~

Conceptual diagram:

~~~text
       p1             p2          e
        \              \          |
       ...             ...       ...

Step 1:                link(p2, e) = p3

Step 2:                link(p1, p3) = new root
~~~

If there was only one subtree, it becomes the new heap. If there were no subtrees, the heap becomes empty.

### 7.3. Why Two Passes?

Merging all subtrees sequentially in one direction can create heavily skewed shapes and make later `delete_min` operations more expensive. Two-pass pairing forms pairs first, then folds results from right to left. This is the classic standard rule for pairing heaps; it preserves heap-order and yields strong amortized performance for `delete_min`.

Crucially, two-pass pairing does not turn the tree into a complete tree and does not guarantee equal branch heights. A pairing heap remains a self-adjusting multiway tree.

## 8. Delete-Min Pseudocode

~~~text
delete_min(H):
    if H.root is empty:
        raise error or return EMPTY

    min_node = H.root
    children = detach child list of min_node

    # Pass one: pair adjacent trees from left to right.
    paired = []
    while children has at least two trees:
        a = take first tree
        b = take next tree
        paired.append(link(a, b))

    if one odd tree remains:
        paired.append(that tree)

    # Pass two: merge from right to left.
    if paired is empty:
        H.root = None
    else:
        result = paired[-1]
        for each tree x in paired[:-1] in reverse order:
            result = link(x, result)
        H.root = result

    return min_node.key
~~~

Detaching the child list must ensure each subtree becomes an independent root before linking: clear stale **parent**, **prev**, and **next** pointers properly while leaving subtrees underneath intact.

### 8.1. Actual Cost in Terms of Root Degree

Let d be the number of direct children of the deleted root:

- Pass one performs roughly `floor(d/2)` links.
- Pass two performs at most `ceil(d/2)-1` links.
- Total links are O(d).
- Traversing/detaching the list of d subtrees is also O(d).

Because d can reach O(n), a single `delete_min` has O(n) actual worst-case time. Standard amortized analysis of pairing heaps gives `delete_min` an O(log n) amortized cost across an operation sequence; never confuse the amortized bound with the single-call worst-case bound.

## 9. Python Implementation with First-Child/Next-Sibling

The example below implements a min-pairing heap with:

- **child**: first child.
- **next**: next sibling.
- **parent**: parent.
- **prev**: previous sibling, or parent if first child.

Meld is destructive: the source heap is emptied after merging. **insert** returns a node handle so `decrease_key` can be demonstrated.

~~~python
class PairNode:
    __slots__ = ("key", "child", "next", "prev", "parent")

    def __init__(self, key):
        self.key = key
        self.child = None
        self.next = None
        self.prev = None
        self.parent = None


class PairingHeap:
    def __init__(self):
        self.root = None
        self.size = 0

    @staticmethod
    def _link(a, b):
        if a is None:
            return b
        if b is None:
            return a

        # a will be the root with the smaller key.
        if b.key < a.key:
            a, b = b, a

        # Attach b as the first child of a.
        b.parent = a
        b.prev = a
        b.next = a.child

        if a.child is not None:
            a.child.prev = b

        a.child = b
        return a

    def meld(self, other):
        if other is self:
            return self

        self.root = self._link(self.root, other.root)
        self.size += other.size

        # Destructive meld: other no longer owns a tree.
        other.root = None
        other.size = 0
        return self

    def insert(self, key):
        node = PairNode(key)
        self.root = self._link(self.root, node)
        self.size += 1
        return node

    def find_min(self):
        if self.root is None:
            raise IndexError("find_min on empty heap")
        return self.root.key

    def delete_min(self):
        if self.root is None:
            raise IndexError("delete_min on empty heap")

        old_root = self.root
        result_key = old_root.key

        # Detach all subtrees into independent roots.
        children = []
        child = old_root.child

        while child is not None:
            next_child = child.next

            child.parent = None
            child.prev = None
            child.next = None

            children.append(child)
            child = next_child

        old_root.child = None
        old_root.parent = None
        old_root.prev = None
        old_root.next = None

        # Pass one: pair left to right.
        paired = []
        i = 0

        while i + 1 < len(children):
            paired.append(self._link(children[i], children[i + 1]))
            i += 2

        if i < len(children):
            paired.append(children[i])

        # Pass two: merge right to left.
        if not paired:
            self.root = None
        else:
            new_root = paired[-1]
            for tree in reversed(paired[:-1]):
                new_root = self._link(tree, new_root)
            self.root = new_root

        self.size -= 1
        return result_key

    def decrease_key(self, node, new_key):
        if node is not self.root:
            parent = node.parent
            previous = node.prev
            if parent is None or previous is None:
                raise ValueError("node handle does not belong to valid heap")

        if new_key > node.key:
            raise ValueError("decrease_key cannot increase key")

        if new_key == node.key:
            return

        node.key = new_key

        if node is self.root:
            return

        following = node.next

        # Detach node from parent's child list.
        if previous is parent:
            parent.child = following
        else:
            previous.next = following

        if following is not None:
            following.prev = previous

        # Node becomes an independent root, keeping its children.
        node.parent = None
        node.prev = None
        node.next = None

        self.root = self._link(self.root, node)
~~~

### 9.1. Handle API Limitations

**decrease_key** assumes the node handle is alive and belongs to the current heap. If a caller passes a deleted handle or one from another heap, a production implementation needs ownership/generation tracking to reject safely. The example illustrates cutting and melding; it does not keep a registry to validate every handle.

In a heap without **prev** or parent pointers, finding a node in a sibling list can require traversal. In that case, you cannot claim O(1) cut pointer work.

### 9.2. Why Doesn't _link Traverse the Tree?

**_link** accepts two roots already detached from sibling lists. It never walks their descendants. The entire losing subtree is attached as one unit as a child of the winning root. Thus a single link performs a fixed number of comparisons and pointer assignments.

## 10. Tracing Delete-Min on an Example

Suppose root 2 has five subtrees with roots 8, 5, 7, 4, 9:

~~~text
                  2
           /   /   |   \   \
          8   5    7    4   9
~~~

**Pass one — pair left to right:**

- `link(8,5)` → root 5.
- `link(7,4)` → root 4.
- 9 is odd, left as is.

Resulting list of heaps: 5, 4, 9.

**Pass two — merge right to left:**

- `link(4,9)` → root 4.
- `link(5,4)` → root 4.

The new heap has root 4. Every link keeps the losing tree as the first child of the winning tree; old children remain in the sibling list.

This example traces only the subtree roots for readability. Subtrees below roots 8, 5, 7, 4, and 9 stay intact across links.

## 11. Decrease-Key and the Cut Operation

Pairing heaps often support **decrease_key** when given a node handle. In a min-heap, lowering a node's key can violate its parent relationship:

~~~text
Before:
          3
         /
        8
       /
      12

Decrease key 12 down to 1:
          3
         /
        8
       /
       1       <- violation because 8 > 1
~~~

Repair steps:

1. Change the node's key to the new value.
2. If the node is not the root, cut it from its parent's child list.
3. Keep the node's own children intact; the node becomes a separate heap.
4. Meld that node with the current heap.

~~~text
After cut and meld:
          1
         /
        3
       /
      8
~~~

The diagram shows just one possible resulting layout; exact child ordering depends on the implementation.

### 11.1. Why Does Cut-and-Meld Preserve Heap-Order?

After decreasing the key, the subtree rooted at the node remains internally a valid heap because the key only got smaller; relations between the node and its children stay valid if they held previously. However, its relation with its old parent may break, so we cut it from the parent. Linking that subtree with the main heap then compares the two roots and places the larger under the smaller. Global heap-order is restored.

### 11.2. Do Not Equate Pointer Work with Amortized Complexity

With `parent`/`prev` pointers, detaching a node from its sibling list and linking it with the root takes O(1) actual pointer updates. However, **the amortized complexity of `decrease_key` in classic pairing heaps has subtle analysis and depends on the variant**. Do not infer from O(1) cut/meld pointer work that `decrease_key` is guaranteed O(1) amortized like in a Fibonacci heap.

If a problem relies heavily on `decrease_key` with strict theoretical guarantees, compare the exact pairing heap variant against a Fibonacci heap or other specialized structures.

## 12. Complexity: Worst-Case vs. Amortized

Separate two perspectives:

- **Single-operation worst-case:** maximum cost of one individual call.
- **Amortized:** guaranteed average cost over a sequence of operations, spreading rare expensive calls across cheaper ones.

For common two-pass pairing heaps:

| Operation | Typical Pointer-Work Cost | Notes |
| --- | --- | --- |
| Find-min | O(1) worst-case | Read root |
| Link / meld | O(1) worst-case | Compare two roots, attach one tree |
| Insert | O(1) worst-case for link | Create node and meld with root |
| Delete-min | O(d) worst-case, d = root's child count | Pair all subtrees; O(log n) amortized in standard analysis |
| Decrease-key | O(1) pointer work with handle and prev/parent | Subtle amortized bound depending on variant; do not assume O(1) by default |
| Build from n keys via insert | O(n) pointer work | Each insert is a single link |

Amortized bounds of pairing heaps have been studied across multiple variants. The table presents standard guarantees for core operations and emphasizes that `decrease-key` should not be assigned an O(1) amortized bound without citing the specific variant and theorem.

### 12.1. Why Can One Delete-Min Be O(n)?

A root can have `d = n-1` children if every other element was linked directly under the root. When deleting the root, the algorithm must traverse and pair all d subtrees. Thus that single call can perform O(n) links/traversals.

Amortized analysis proves such high-degree states cannot make every `delete_min` expensive; cost averages out over the sequence. Never substitute an amortized bound for a single-call worst-case bound.

### 12.2. Pairing Heaps and Fibonacci Heaps

Fibonacci heaps guarantee O(1) amortized `insert`, `meld`, and `decrease-key`, plus O(log n) amortized `extract-min`. Pairing heaps are simpler and often perform well in practice, yet should not automatically be credited with the same theoretical guarantees as Fibonacci heaps.

The choice depends on workload, implementation complexity, memory, cache behavior, and how critical formal amortized bounds are.

## 13. Checking Pairing Heap Invariants

A validator should verify at least:

1. Root exists if `size > 0`; root is None if `size = 0`.
2. Root has no `parent`, `prev`, or `next`.
3. For every parent–child edge, `parent.key <= child.key` (min-heap).
4. **child.parent** points to the exact parent.
5. The first child has `prev` pointing to the parent.
6. Subsequent siblings have `prev` pointing to the preceding sibling.
7. If `x.next` exists, **x.next.prev is x**.
8. No cycles or nodes appearing multiple times.
9. Visited node count matches `size` if the heap stores a counter.

Do not check complete-tree shape like a binary heap; a pairing heap has no such invariant.

### 13.1. Python Validator

~~~python
def validate_pairing_heap(heap):
    root = heap.root

    if root is None:
        return heap.size == 0

    if root.parent is not None:
        return False
    if root.prev is not None or root.next is not None:
        return False

    seen = set()
    stack = [root]

    while stack:
        node = stack.pop()
        identity = id(node)

        if identity in seen:
            return False
        seen.add(identity)

        child = node.child
        previous = node
        sibling_chain = set()

        while child is not None:
            child_id = id(child)

            # Detect cycle in sibling list.
            if child_id in sibling_chain:
                return False
            sibling_chain.add(child_id)

            if child.parent is not node:
                return False
            if child.prev is not previous:
                return False
            if child.key < node.key:
                return False

            if child_id in seen:
                return False

            stack.append(child)
            previous = child
            child = child.next

        # Check node's back links to parent/sibling.
        if node is not root:
            if node.parent is None or node.prev is None:
                return False

            if node.prev is node.parent:
                if node.parent.child is not node:
                    return False
            else:
                if node.prev.next is not node:
                    return False
                if node.prev.parent is not node.parent:
                    return False

            if node.next is not None:
                if node.next.prev is not node:
                    return False
                if node.next.parent is not node.parent:
                    return False

    return len(seen) == heap.size
~~~

The validator uses an identity set to detect reused nodes or cycles. It checks a min-heap; a max-pairing heap needs the comparison flipped to `parent >= child`.

## 14. Testing Operations

Tests should verify both returned values and structural invariants after every operation.

~~~python
heap = PairingHeap()

handles = [
    heap.insert(8),
    heap.insert(3),
    heap.insert(6),
    heap.insert(5),
    heap.insert(2),
]

assert heap.find_min() == 2
assert validate_pairing_heap(heap)

assert heap.delete_min() == 2
assert heap.find_min() == 3
assert validate_pairing_heap(heap)

# Decrease key of a non-root node.
heap.decrease_key(handles[0], 1)
assert heap.find_min() == 1
assert validate_pairing_heap(heap)

# Repeated deletes must return keys in non-decreasing order.
removed = []
while heap.size:
    removed.append(heap.delete_min())
    assert validate_pairing_heap(heap)

assert removed == sorted(removed)
~~~

Testing destructive meld:

~~~python
left = PairingHeap()
right = PairingHeap()

for key in [4, 9, 12]:
    left.insert(key)

for key in [2, 7, 10]:
    right.insert(key)

left.meld(right)

assert left.size == 6
assert right.size == 0
assert left.find_min() == 2
assert validate_pairing_heap(left)
assert validate_pairing_heap(right)
~~~

Edge cases to include:

- Empty heap.
- Single-node heap.
- Root with no children.
- Root with one child.
- Root with odd and even child counts.
- Many equal keys.
- `decrease_key` on the root.
- `decrease_key` on first child and middle/last siblings.
- Meld with an empty heap.
- Meld two heaps with equal roots.
- Repeated `delete_min` until empty.

### 14.1. Reference Model

A sorted list can serve as a reference model:

~~~python
reference = []

# After each insert(key):
reference.append(key)

# After each delete_min():
expected = min(reference)
reference.remove(expected)
assert heap.delete_min() == expected

# After each operation:
assert heap.find_min() == min(reference) if reference else heap.root is None
assert validate_pairing_heap(heap)
~~~

For `decrease_key`, update the exact element identified by its handle in the reference model. When duplicate keys exist, give each entry a unique ID so two elements are never confused.

## 15. When Should You Use a Pairing Heap?

A pairing heap is worth considering when:

- The application frequently melds two priority queues.
- You want a tree-based heap with a simple link operation.
- Node handles are needed to update priorities of specific items.
- You want an implementation simpler in practice than a Fibonacci heap.
- Data does not need global ordering; only extracting the highest-priority item is needed.

Examples:

- Merging job queues from multiple workers.
- Graph algorithms that merge multiple priority queues.
- Schedulers merging task groups.
- Event simulation where the earliest timestamp is always extracted.

If there is only a single priority queue, no melding, and no handle-based `decrease_key`, a binary heap is usually simpler and tighter. If strong amortized bounds for `decrease_key` are essential, a Fibonacci heap or specialized structure may fit better depending on requirements.

## 16. Common Mistakes

1. **Confusing a pairing heap with a binary heap.** A pairing heap is not a complete binary tree.
2. **Sorting siblings by key.** Heap-order constrains only parent–child pairs, not sibling order.
3. **Linking by appending the losing tree at the end of the child list.** This may stay valid yet deviates from the common first-child convention; stay consistent with the representation.
4. **Forgetting to save the old first child when attaching the loser.** Loses the existing child list.
5. **Forgetting to update `prev` of the old first child.** Corrupts backward links.
6. **Failing to clear old `parent`/`prev`/`next` before pairing a root's subtrees.** A subtree could retain stale sibling links and form cycles.
7. **Merging in `delete_min` with only a single left-to-right pass.** That is not the standard two-pass procedure covered here.
8. **Getting pass two's direction backward.** Pass-one results must merge from right to left.
9. **Dropping the odd trailing subtree.** If the root has an odd number of children, the final tree must still join the new heap.
10. **Confusing O(log n) amortized with O(log n) worst-case per `delete_min`.** A single call can pair O(n) subtrees.
11. **Inferring O(1) amortized `decrease_key` from pointer assignment count.** Amortized analysis of pairing heaps is subtle and variant-dependent.
12. **Using a handle after its node has been deleted.** The handle is invalid; implementations must specify ownership/lifetime.
13. **Continuing to use the source heap after melding.** Under destructive meld, the source heap must be emptied.
14. **Skipping cycle and shared-node checks.** A validator walking only downward can loop forever.
15. **Applying binary-heap complete-tree checks.** Pairing heaps do not have that shape invariant.

## 17. Practice Exercises and Hints

**Exercise 1.** A min-pairing heap has root 4 and three direct children 7, 5, 9. Is the structure valid? Do the children need to be ascending?

*Hint:* Valid if each subtree is also a heap; children only need to be >= 4, no sibling ordering is required.

**Exercise 2.** Link two heaps with roots 8 and 3. Which root wins and where is the other tree attached?

*Hint:* 3 wins; the tree rooted at 8 becomes the first child of root 3.

**Exercise 3.** A deleted root has 5 subtrees. How many resulting heaps does pass one produce before pass two?

*Hint:* Two pairs merged plus one odd trailing tree; 3 heaps total.

**Exercise 4.** Why does pass two merge from right to left rather than continuing left to right?

*Hint:* This is the standard two-pass pairing rule, avoiding sequential left-folding that can create poor shapes; merge order is an essential part of the algorithm.

**Exercise 5.** A root has 100 direct children. Roughly how many links does `delete_min` perform asymptotically?

*Hint:* O(d) with d=100; pass one performs 50 links, pass two up to 49 links.

**Exercise 6.** Why can `delete_min` be O(n) worst-case yet O(log n) amortized in standard analysis?

*Hint:* A single root can accumulate O(n) children, yet operation costs amortize across the sequence; amortized is not a single-call worst-case bound.

**Exercise 7.** A non-root node decreases its key below its parent's key. Why is changing the key alone wrong?

*Hint:* It violates parent–child heap-order; you must cut the node from its child list and meld it back with the root.

**Exercise 8.** If a node has a `parent` pointer but no `prev` pointer, is detaching it from its sibling list always O(1)?

*Hint:* No. You may have to traverse from the head of the child list to locate the preceding sibling.

**Exercise 9.** Two empty heaps are melded. What are the result and source-heap state under destructive semantics in this lesson?

*Hint:* The destination heap stays empty; the source heap is also empty with size 0.

**Exercise 10.** Why shouldn't you promise O(1) amortized `decrease_key` for a pairing heap just because cut and link use O(1) pointer operations?

*Hint:* Amortized cost depends on the full operation sequence and heap variant; theoretical bounds for `decrease_key` are more complex than local pointer assignments.

## 18. Key Takeaways

- A **pairing heap** is a heap-ordered multiway tree; a min-heap puts the smallest element at the root with each parent `<=` each child.
- The tree needs no complete shape, has no fixed child-count limit, and imposes no sibling ordering.
- First-child/next-sibling representation uses **child**, **next**, and typically **parent/prev** for efficient node cutting.
- **Link** compares two roots, keeps the smaller root, and attaches the larger root as its first child; cost is O(1).
- **Meld** links two roots; **insert** melds the current heap with a single-node heap; **find-min** reads the root in O(1).
- **Delete-min** removes the root and combines its subtrees via two-pass pairing: pair left to right, merge results right to left.
- `delete_min` can take O(n) worst-case for a single call on a high-degree root, yet is O(log n) amortized in standard analyses.
- `decrease_key` cuts and melds in O(1) pointer work with handles and back-links; its theoretical amortized bound is subtle and not O(1) by default.
- Destructive meld must empty the source heap and prevent two heaps from sharing ownership of a single tree.
- Validators must check heap-order, `parent`/`prev`/`next`, root, size, cycles, and shared nodes; do not check complete shape.
- Pairing heaps fit when melding or handle-based operations matter; binary heaps are usually tighter for simple priority queues.

When deleting the minimum element, remember that the root is not simply discarded: **all of its subtrees must be merged back into a single heap**. Two-pass pairing defines a clear merging order, while `link` preserves heap-order by always placing the larger root beneath the smaller root.
