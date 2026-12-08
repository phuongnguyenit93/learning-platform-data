# Building a Balanced BST from a Sorted Key Sequence

> **Chapter:** Binary Search Trees  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A Binary Search Tree (*BST*) allows searching for a key by comparing at the current node and going left or right. Yet a BST is not automatically fast: inserting ascending keys sequentially into an empty tree typically makes each new key the right child of the previous one, forming a **chain** whose height nearly equals the number of nodes. Searching can then take `O(n)`.

When we already have a **sorted** sequence of keys, we can build a balanced BST right from the start by picking the **middle element as the root**, and applying the same procedure to the left half and right half. Each step splits the problem into two segments of nearly equal size; the resulting tree has height `O(log n)` and is constructed in `O(n)` time.

This lesson covers input preconditions, the BST ordering invariant, midpoint selection, height proof, Python/C++ implementations, the variant for a sorted linked list, and limitations once the tree starts accepting insertions or deletions. This connects **arrays, linked lists, trees, and complexity** within `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. BST and the Ordering Invariant

For a BST containing distinct keys, at every node `u`:

\[
\forall x\in left(u): x.key < u.key
\]
\[
\forall y\in right(u): y.key > u.key.
\]

That means **every key** in the left subtree is smaller than the node's key, and every key in the right subtree is greater than the node's key. Checking only the two direct children is insufficient.

Example:

```text
             8
           /   \
          3     12
         / \    / \
        1   6  10  14

The left subtree of 8 contains only keys < 8.
The right subtree of 8 contains only keys > 8.
```

Search property:

- If the target key equals the current node's key: found.
- If smaller: any valid location can only lie in the left subtree.
- If greater: any valid location can only lie in the right subtree.

Therefore, search follows a single path from the root downward, taking `O(h)` time where `h` is tree height. A balanced BST keeps `h=O(log n)`; a skewed BST can have `h=O(n)`.

### 1.1. Inorder Traversal Returns Ascending Keys

For a BST with distinct keys, **inorder** traversal (left → node → right) yields keys in ascending order:

```text
             8
           /   \
          3     12
         / \    / \
        1   6  10  14

Inorder: 1, 3, 6, 8, 10, 12, 14
```

This is a useful check after building the tree. However, an ascending inorder sequence only checks one outward aspect of order; when validating a general BST, use **lower/upper bounds** on each branch to catch violations deep in the tree.

## 2. Preconditions on the Input Sequence

The simplest builder accepts a sequence:

\[
A[0],A[1],\ldots,A[n-1]
\]

that is **strictly increasing**:

\[
A[i-1] < A[i]\quad \text{for all }1\le i<n.
\]

This guarantees all keys are distinct and form a total order compatible with BST comparisons.

### 2.1. If the Sequence Is Not Yet Sorted

You cannot pick the middle element by index and assume both halves satisfy the BST invariant. You must sort first:

- Check if already increasing: `O(n)`.
- If not, sort: typically `O(n\log n)`.
- Build the tree from the sorted sequence: `O(n)`.

Total time when sorting is needed remains `O(n\log n)`. If the data is already sorted from an upstream source, we avoid that step.

### 2.2. If Duplicate Keys Exist

This lesson uses a **strict BST with distinct keys**. When data has duplicate keys, establish the contract before building:

1. **Map:** each key has one node; duplicates merge or update values.
2. **Multiset:** one node stores `count` occurrences of the key; tree order remains strict by key.
3. **Composite key:** use `(key, unique_id)` pairs to form a total order if each duplicate-key record must remain a separate entry.
4. **One-sided equality rule:** can be defined, yet must be applied consistently across search/insert/delete and can skew the tree when many keys are equal.

Do not silently drop duplicate keys, and do not split an array of identical keys in half across both sides of the root if the contract requires `left < root < right`.

## 3. Idea: Picking the Median as Root

Given a sorted slice expressed as a half-open index range `[lo, hi)`:

- If `lo=hi`, the range is empty; return an empty subtree.
- Compute `mid = lo + (hi-lo)//2`.
- Create a node with key `A[mid]`.
- Build the left subtree from `[lo, mid)`.
- Build the right subtree from `[mid+1, hi)`.

```text
A = [1, 3, 6, 8, 10, 12, 14]

lo=0, hi=7, mid=3
             8
           /   \
  [1,3,6]       [10,12,14]
    mid=1          mid=5
      3              12
     / \            /  \
    1   6          10  14
```

Both halves have three keys, so root 8 has two subtrees of equal size. Each subtree recursively picks the median of its own segment.

### 3.1. Choosing the Middle Index for Even Counts

When a segment has an even number of elements, there are **two middle elements**. Picking either the lower median or upper median produces a balanced tree.

For `[0,4)` with four elements, `lo + (hi-lo)//2` selects the **upper middle element** (index 2). Choosing the lower middle still leaves both subtrees differing by at most one node.

What matters is not choosing one unique median, but keeping both subranges **nearly equal in size** and not re-including the root key in either subrange.

### 3.2. Why Use a Half-Open Interval?

The interval `[lo,hi)` consists of indices `lo, lo+1, ..., hi-1`:

- Interval length is `hi-lo`.
- Interval is empty when `lo=hi`.
- Left subtree ends at `mid` excluding `mid`.
- Right subtree starts at `mid+1`.

This convention avoids off-by-one boundary bugs and avoids needing `hi+1`. In C/C++, computing `lo + (hi - lo) / 2` also avoids potential integer overflow in `(lo + hi) / 2`.

## 4. Balanced BST Construction Algorithm

Pseudocode:

```text
BUILD(A, lo, hi, parent):
    if lo == hi:
        return null

    mid = lo + (hi - lo) // 2
    node = new Node(A[mid])
    node.parent = parent

    node.left  = BUILD(A, lo, mid, node)
    node.right = BUILD(A, mid + 1, hi, node)

    return node

BUILD_BST(A):
    require A strictly increasing
    return BUILD(A, 0, length(A), null)
```

Each element becomes exactly one node. The left subtree receives only keys before the median; the right subtree receives only keys after the median.

### 4.1. Correctness Invariant per Call

For any call `BUILD(A, lo, hi, parent)`:

1. Slice `A[lo:hi]` is strictly increasing.
2. If non-empty, the returned root has key `A[mid]`.
3. All keys in the left tree come from `[lo, mid)` and are therefore smaller than the root's key.
4. All keys in the right tree come from `[mid+1, hi)` and are therefore greater than the root's key.
5. Every node in the returned subtree has valid parent–child links; the subtree root's `parent` equals the passed-in caller node.
6. Every element in the range is used exactly once.

Thus, the returned tree satisfies the strict BST invariant and contains the exact input key set.

## 5. Python Example: Building from a Sorted List

We use nodes with `parent`, `left`, and `right`. The `parent` field is optional for BST lookup, yet helpful when walking upward from a node to the root or updating a found node.

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class BSTNode:
    key: int
    left: BSTNode | None = None
    right: BSTNode | None = None
    parent: BSTNode | None = None


def build_balanced_bst(keys: list[int]) -> BSTNode | None:
    """Build a balanced BST from a strictly increasing key sequence."""
    for i in range(1, len(keys)):
        if keys[i - 1] >= keys[i]:
            raise ValueError("keys must be strictly increasing")

    def build(lo: int, hi: int, parent: BSTNode | None) -> BSTNode | None:
        if lo >= hi:
            return None

        mid = lo + (hi - lo) // 2
        node = BSTNode(key=keys[mid], parent=parent)

        node.left = build(lo, mid, node)
        node.right = build(mid + 1, hi, node)
        return node

    return build(0, len(keys), None)


def inorder(root: BSTNode | None) -> list[int]:
    result: list[int] = []
    stack: list[BSTNode] = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.key)
        current = current.right

    return result


keys = [1, 3, 6, 8, 10, 12, 14]
root = build_balanced_bst(keys)

assert root is not None
assert root.key == 8
assert inorder(root) == keys
assert root.parent is None
assert root.left is not None and root.left.parent is root
assert root.right is not None and root.right.parent is root
```

Validating strict increase takes `O(n)` time and `O(1)` auxiliary space. Tree construction uses indices and **does not allocate sublists via slicing** in each call.

### 5.1. Why Avoid Slicing at Every Step?

Writing concisely like:

```python
left = build(keys[:mid])
right = build(keys[mid + 1:])
```

allocates new lists. At every level, many elements are copied into sublists; total elements copied across levels can reach `O(n\log n)`. Using two indices `lo`, `hi` keeps the input sequence intact and allocates one node per key, keeping build time `O(n)`.

### 5.2. Counting Nodes and Height Iteratively

We can verify node count and height without recursion:

```python
def count_and_height(root: BSTNode | None) -> tuple[int, int]:
    if root is None:
        return 0, -1  # height measured in edges

    count = 0
    height = -1
    stack = [(root, 0)]

    while stack:
        node, depth = stack.pop()
        count += 1
        height = max(height, depth)

        if node.left is not None:
            stack.append((node.left, depth + 1))
        if node.right is not None:
            stack.append((node.right, depth + 1))

    return count, height


assert count_and_height(root) == (7, 2)
```

This check uses a stack of pending nodes. Since a BST is binary, this stack holds at most one sibling branch per level, keeping auxiliary space `O(h)`; for general trees with high branching factor, pushing all children can reach `O(n)`. If measuring only a newly built balanced tree, recursion is also only `O(log n)` deep; if inspecting arbitrary potentially very deep trees, use an explicit frame iterator or iterative traversal.

## 6. Proof of Balance and Logarithmic Height

Let `n` be the number of keys in a non-empty call. Choosing the median gives subtree sizes:

\[
n_L=\left\lfloor\frac{n-1}{2}\right\rfloor,\qquad
n_R=\left\lceil\frac{n-1}{2}\right\rceil.
\]

Therefore:

\[
|n_L-n_R|\le 1.
\]

Each subtree holds at most roughly half the keys of the current tree. After each level, problem size shrinks exponentially:

\[
n,\ \frac n2,\ \frac n4,\ \frac n8,\ldots
\]

The number of splits until reaching size 0 or 1 is `O(log n)`. Thus height is:

\[
h=O(\log n).
\]

With this median rule, edge-based height achieves the minimum possible for that node count:

\[
h\le \left\lceil\log_2(n+1)\right\rceil-1
\quad (n\ge 1).
\]

This bound applies to the **height of the newly built tree**. It does not automatically guarantee height remains logarithmic after an arbitrary sequence of updates.

### 6.1. Maximum Nodes for a Given Height

A binary tree of height `h` (counting edges) has at most:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nodes. A balanced tree nearly fills each level, so logarithmic height suffices to hold `n` nodes.

### 6.2. Balanced Does Not Mean Every Level Is Full

For `n=6`, the tree can look like:

```text
             6
           /   \
          3     10
         / \    /
        1   4  8
```

Some slots on the last level are empty. What is required is that both subtrees have nearly equal size at every split, not that all leaves sit on the exact same level for every node count.

## 7. Complexity Analysis

Each call processes one root node and splits two subranges. There are exactly `n` node-creating calls and each key is read once.

| Component | Complexity |
|---|---|
| Strict increase validation | `O(n)` time, `O(1)` auxiliary |
| Creating nodes | `O(n)` time |
| Attaching two child links and parent | `O(1)` per node |
| Total build time | `O(n)` |
| Output node count | `O(n)` memory |
| Recursive call stack | `O(log n)` |
| Auxiliary space beyond tree and input | `O(log n)` for call stack |

We can write the recurrence:

\[
T(n)=T(n_L)+T(n_R)+O(1)=O(n).
\]

Work per node is constant, and there are exactly `n` nodes.

**Do not confuse** `O(n)` memory for the resulting tree with `O(log n)` auxiliary space. The tree itself must store `n` nodes; the recursion stack only holds active calls along one root-to-leaf path.

## 8. Building a BST from a Sorted Linked List

When the input is an **array/list with O(1) indexed access**, picking the median takes `O(1)` per call. For a singly linked list, you cannot jump straight to the middle node; scanning from the start of the segment in every call raises total cost to `O(n\log n)`.

There is an `O(n)` construction by simulating inorder traversal:

1. Know the node count `n` in advance.
2. Build the left subtree with roughly `n//2` nodes.
3. Use a `cursor` pointer as the current root, then advance `cursor` to the next node.
4. Build the right subtree with the remaining nodes.

```text
BUILD_FROM_LIST(size):
    if size == 0:
        return null

    left_size = size // 2
    left = BUILD_FROM_LIST(left_size)

    root = new Node(cursor.key)
    cursor = cursor.next

    root.left = left
    root.right = BUILD_FROM_LIST(size - left_size - 1)
    return root
```

Even without jumping directly to the middle, the inorder sequence of the built tree matches the list order. Call stack depth is only `O(log n)` because `size` halves at each level.

### 8.1. Python Example for a Linked List

```python
@dataclass(slots=True)
class ListNode:
    key: int
    next: ListNode | None = None


def build_bst_from_sorted_linked_list(
    head: ListNode | None,
    size: int,
) -> BSTNode | None:
    if size < 0:
        raise ValueError("size must be non-negative")

    cursor = head

    def build(count: int, parent: BSTNode | None) -> BSTNode | None:
        nonlocal cursor
        if count == 0:
            return None

        left_count = count // 2
        left = build(left_count, None)

        if cursor is None:
            raise ValueError("list has fewer nodes than size")

        node = BSTNode(key=cursor.key, parent=parent)
        cursor = cursor.next

        node.left = left
        if left is not None:
            left.parent = node

        node.right = build(count - left_count - 1, node)
        return node

    root = build(size, None)

    if cursor is not None:
        raise ValueError("list has more nodes than size")

    return root


linked = ListNode(1, ListNode(3, ListNode(6, ListNode(8,
         ListNode(10, ListNode(12, ListNode(14)))))))

linked_bst = build_bst_from_sorted_linked_list(linked, 7)
assert inorder(linked_bst) == [1, 3, 6, 8, 10, 12, 14]
```

This function assumes the list is finite, acyclic, strictly increasing, and `size` equals the exact node count. Checking `size` catches mismatched declared lengths; for untrusted inputs, verify ordering and acyclicity separately. The output tree allocates fresh nodes; the source list is not modified.

## 9. C++ Example: Building a BST with `unique_ptr`

In C++, `std::unique_ptr` expresses unique ownership of subtrees by their parent. The `parent` pointer is a **non-owning** back-link.

```cpp
#include <cstddef>
#include <memory>
#include <stdexcept>
#include <vector>

struct Node {
    int key;
    Node* parent = nullptr;
    std::unique_ptr<Node> left;
    std::unique_ptr<Node> right;

    explicit Node(int value) : key(value) {}
};

std::unique_ptr<Node> build_range(
    const std::vector<int>& keys,
    std::size_t lo,
    std::size_t hi,
    Node* parent
) {
    if (lo >= hi) {
        return nullptr;
    }

    const std::size_t mid = lo + (hi - lo) / 2;
    auto root = std::make_unique<Node>(keys[mid]);
    root->parent = parent;

    Node* root_ptr = root.get();
    root->left = build_range(keys, lo, mid, root_ptr);
    root->right = build_range(keys, mid + 1, hi, root_ptr);

    return root;
}

std::unique_ptr<Node> build_balanced_bst(
    const std::vector<int>& keys
) {
    for (std::size_t i = 1; i < keys.size(); ++i) {
        if (keys[i - 1] >= keys[i]) {
            throw std::invalid_argument(
                "keys must be strictly increasing"
            );
        }
    }

    return build_range(keys, 0, keys.size(), nullptr);
}
```

Small check:

```cpp
#include <cassert>

int main() {
    const std::vector<int> keys{1, 3, 6, 8, 10, 12, 14};
    auto root = build_balanced_bst(keys);

    assert(root);
    assert(root->key == 8);
    assert(root->parent == nullptr);
    assert(root->left && root->left->key == 3);
    assert(root->right && root->right->key == 12);
    assert(root->left->parent == root.get());
}
```

In C++, note:

- `root_ptr` is merely a temporary observer pointer to the object owned by `root`; moving `unique_ptr` into a parent member does not change the child object's address.
- When the tree is destroyed, `unique_ptr` destroys subtrees along ownership links. A balanced tree has `O(log n)` destruction depth, yet if the tree is later mutated into a very deep chain, revisit the destruction strategy.
- To preserve iterators/references to nodes across restructuring, understand the API and object lifetimes precisely; never dereference pointers to deleted nodes.

## 10. Validating the BST After Construction

Inorder traversal verifies that the key sequence is strictly increasing:

```python
def is_strict_bst(root: BSTNode | None) -> bool:
    stack: list[BSTNode] = []
    current = root
    previous: int | None = None
    has_previous = False

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()

        if has_previous and not previous < current.key:
            return False

        previous = current.key
        has_previous = True
        current = current.right

    return True


assert is_strict_bst(root)
```

A more general verification traverses with bounds:

```python
def validate_bst_bounds(root: BSTNode | None) -> bool:
    if root is None:
        return True

    stack = [(root, None, None, None)]
    seen: set[int] = set()

    while stack:
        node, lower, upper, expected_parent = stack.pop()

        if id(node) in seen:
            return False
        seen.add(id(node))

        if node.parent is not expected_parent:
            return False
        if lower is not None and not lower < node.key:
            return False
        if upper is not None and not node.key < upper:
            return False

        if node.left is not None:
            stack.append((node.left, lower, node.key, node))
        if node.right is not None:
            stack.append((node.right, node.key, upper, node))

    return True


assert validate_bst_bounds(root)
```

The second function checks **the global BST invariant**, `parent` links, and that no node appears more than once in the tree. If `None` can be a valid key, use a dedicated sentinel instead of `None` for bounds; this example assumes integer keys.

### 10.1. Checking Height Balance

An order-valid BST need not be balanced. We can check the height difference between the two subtrees at every node in a postorder pass:

```python
def is_height_balanced(root: BSTNode | None) -> bool:
    if root is None:
        return True

    heights: dict[int, int] = {}
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if not expanded:
            stack.append((node, True))
            if node.right is not None:
                stack.append((node.right, False))
            if node.left is not None:
                stack.append((node.left, False))
        else:
            left_h = heights.get(id(node.left), -1)
            right_h = heights.get(id(node.right), -1)

            if abs(left_h - right_h) > 1:
                return False

            heights[id(node)] = 1 + max(left_h, right_h)

    return True


assert is_height_balanced(root)
```

This is the AVL-style balance condition: the height difference between two subtrees at **every node** is at most 1. Trees built from medians satisfy this condition. The `heights` table uses `O(n)` auxiliary memory; this can be optimized with frames carrying height results instead of storing a full dictionary.

## 11. After Construction: Plain BSTs Do Not Self-Balance on Updates

A BST built from medians has height `O(log n)` **at build time**. If new keys are inserted later without rotations/rebalancing, height can grow.

For example, starting from:

```text
      4
     / \
    2   6
   / \ / \
  1  3 5  7
```

Inserting `8,9,10,11` sequentially under plain BST rules:

```text
      4
     / \
    2   6
   / \ / \
  1  3 5  7
             \
              8
               \
                9
                 \
                  10
                   \
                    11
```

The new nodes form a long right branch. Searching for keys at the end of that branch approaches `O(n)` again.

### 11.1. Three Options When Updates Occur

- **Periodic rebuild:** collect inorder into a sorted sequence and rebuild from medians. One-time cost `O(n)`; works well when updates arrive in batches and rebuild pauses are acceptable.
- **Self-balancing BST:** AVL or Red–Black Trees use rotations and balance rules to preserve `O(log n)` height after insert/delete.
- **Accept an unbalanced tree:** reasonable only if data and update order are controlled, or node count is small.

Building balanced once **does not turn a BST into an AVL or Red–Black Tree**. Self-balancing structures must enforce their own invariants after each operation.

### 11.2. Comparing Operations on Initially Balanced vs. Skewed Chain Trees

| Operation | Initially balanced BST | Skewed chain BST |
|---|---:|---:|
| Search | `O(log n)` | `O(n)` |
| Insert new key | `O(log n)` if not yet skewed | `O(n)` |
| Delete key | `O(log n)` if not yet skewed | `O(n)` |
| Inorder traversal | `O(n)` | `O(n)` |
| Recursive search/traversal stack | `O(log n)` | `O(n)` |

For a self-balancing BST, search/insert/delete have `O(log n)` bounds in node count under standard conditions of the structure. Do not apply the "initially balanced" column to arbitrary states after updates.

## 12. Edge Cases and Common Mistakes

| Case / mistake | How to handle |
|---|---|
| Empty sequence | Return empty tree (`None`/`nullptr`) |
| Single key | Create one root node with no children |
| Descending or unsorted sequence | Reject or sort first; never build directly |
| Sequence with duplicate keys | Pick clear map/multiset/composite-key policy |
| Wrong `mid`/boundary | Use half-open `[lo, hi)` and subranges `[lo, mid)`, `[mid+1, hi)` |
| Slicing in every call | Can increase copy time to `O(n log n)`; use indices |
| Forgetting `parent` | Upward paths or parent-dependent operations break |
| Assigning `parent` to source node | Wrong links when building a copy/new tree |
| Confusing "balanced" with "self-balancing" | Later updates can still skew the tree |
| Checking only direct children | Can miss out-of-order keys deep in subtrees |
| Computing `mid=(lo+hi)//2` in overflow-prone integers | Use `lo+(hi-lo)//2` |
| Using plain BST when dynamic ordered updates need balance | Consider AVL/Red–Black Tree or another structure |

### 12.1. Input Validation Is Part of the Contract

When the input sequence comes from a file or user, do not rely on a promise that it is "already sorted" if there is no clear trust boundary. You can:

- Verify in one `O(n)` pass before building.
- Use a data type or API that only produces sorted sequences.
- Document that the builder requires strictly increasing keys and make the caller responsible for the precondition.

You must also ensure the comparison is **consistent** and forms a total order over the key domain. For floats with `NaN`, for instance, standard comparisons do not satisfy the expected ordering properties; a dedicated policy is needed.

## 13. When Should You Build from a Sorted Sequence?

**Appropriate:**

- Initial data is already sorted and a search index is needed.
- There is a static batch of keys or batch updates.
- You want a low-height BST immediately after construction.
- You need key ordering and ascending inorder traversal.

**Consider another structure:**

- Continuous inserts/deletes requiring height guarantees after every update: AVL/Red–Black Tree.
- Only key lookup without ordering: a hash map may fit.
- Nearly immutable data needing range/key lookups on arrays: binary search on a sorted array can be simpler with better locality.
- Priority min/max extraction: a heap suits priority operations, not arbitrary key queries.
- Range queries on out-of-memory data: B-tree/B+ tree are typically worth considering.

Building a BST from a sorted sequence is an indexing technique, not a reason for every application to replace arrays or hash maps with a BST.

## 14. Practice Exercises and Hints

**Exercise 1 — Picking the Root.** Strictly increasing sequence `[2, 4, 7, 9, 12, 15, 18]`. Pick the median as root and draw the next two levels.

*Hint:* Root 9; left from `[2,4,7]` has root 4; right from `[12,15,18]` has root 15.

**Exercise 2 — Half-Open Interval.** With `lo=3`, `hi=8`, compute `mid` via `lo+(hi-lo)//2`. Which indices belong to the left tree, root, and right tree?

*Hint:* `mid=5`; left `[3,5)` has 3,4; root 5; right `[6,8)` has 6,7.

**Exercise 3 — Proving BST.** Why are all keys in the left half of a strictly increasing sequence smaller than the median, and all keys in the right half greater than the median?

*Hint:* Strictly increasing order guarantees every index below `mid` has key smaller than `A[mid]`, and every index above `mid` has key greater than `A[mid]`.

**Exercise 4 — Height.** With `n=1,023` keys, at most how tall in edges is the balanced tree per the bound `ceil(log2(n+1))-1`?

*Hint:* `ceil(log2(1024))-1=10-1=9` edges.

**Exercise 5 — Time Complexity.** Why does building from a sorted array take `O(n)` rather than `O(n log n)` despite making two recursive calls per node?

*Hint:* Each key becomes a root once; total node-creating calls is n, with `O(1)` work per node outside the two child calls.

**Exercise 6 — Slicing.** If each call creates `keys[:mid]` and `keys[mid + 1:]`, why can cost rise to `O(n log n)`?

*Hint:* Elements are copied at each split level; total elements copied across one level can be `O(n)`, across `O(log n)` levels.

**Exercise 7 — Duplicate Keys.** A sequence has 100 keys all equal to 5. Why can't you build a balanced strict BST by placing some 5s on the left and the rest on the right?

*Hint:* A strict BST requires all left keys < 5 and all right keys > 5; equal keys violate that. Aggregate `count` or use composite keys.

**Exercise 8 — Non-Self-Balancing BST.** After building a balanced tree from `[1,2,3,4,5,6,7]`, insert `[8,9,10,11]` sequentially without rotations. What happens to the right branch?

*Hint:* Consecutive larger keys descend right, forming a long branch and potentially increasing height linearly with insertions.

**Exercise 9 — Inorder.** Write the inorder sequence of a BST with root 8, left 3 (children 1 and 6), right 12 (children 10 and 14).

*Hint:* `[1,3,6,8,10,12,14]`.

**Exercise 10 — Linked List.** Why can finding the median by scanning a linked list in every recursive call take `O(n log n)`? How does an inorder cursor reduce this to `O(n)`?

*Hint:* Each level can scan `O(n)` nodes in total; the cursor steps forward through each node once in inorder order.

**Exercise 11 — Parent Pointer.** When building the left subtree of a node `u`, who should the `parent` of the left subtree's root be? Do you need to set `parent` on all descendants again?

*Hint:* The left subtree's root points `parent` to `u`; descendants already received their `parent` inside their own recursive calls.

**Exercise 12 — Validating BST.** Why is checking only `node.left.key < node.key` and `node.right.key > node.key` not enough?

*Hint:* A deep descendant in the left tree could be greater than an ancestor root; pass down lower/upper bounds.

**Exercise 13 — Changing the Median Rule.** For even-length segments, does picking the lower median instead of the upper median still give `O(log n)` height?

*Hint:* Yes; both branches still differ by at most one element.

**Exercise 14 — Choosing a Structure.** Data is already sorted, mostly read by range, and rarely updated. When can a sorted array outperform a BST?

*Hint:* Binary search is `O(log n)`, contiguous data has good locality, and no node allocations are needed; a BST is more useful when key-based updates with an ordered structure are needed.

**Exercise 15 — Dynamic Updates.** An application needs millions of inserts/deletes and wants an `O(log n)` bound per operation. Is building a balanced BST once sufficient?

*Hint:* No. A self-balancing tree like AVL/Red–Black Tree or an explicit rebuild contract is needed.

---

**Key Points:** Given a **strictly increasing** key sequence, picking the median as root and repeating on both halves produces a BST obeying left–root–right order, with subtrees differing in size by at most one node. Each key is used once so building takes **`O(n)` time**, the resulting tree has height **`O(log n)`**, and the recursive version uses **`O(log n)` call stack**. Use half-open intervals and indices to avoid slicing; if input is a linked list, use an inorder cursor to keep `O(n)`. Handle duplicate keys under a clear contract, and remember the BST is only balanced at build time — preserving logarithmic bounds across updates requires AVL, Red–Black Trees, or an explicit balancing/rebuild strategy.
