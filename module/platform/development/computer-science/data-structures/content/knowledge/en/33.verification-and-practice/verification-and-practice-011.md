# Practice Verifying Tree Rotations, Hash Table Deletions, and Dynamic Array Resizing

Verifying data structures goes beyond calling an operation and seeing if the result looks right. An operation can return the expected value while still corrupting internal links, key ordering, or metadata needed for subsequent calls. A reliable approach is defining **invariants**, crafting test cases targeting error-prone boundaries, and comparing outcomes against a simple reference model.

This lesson practices three classic data structure scenarios: **AVL tree rotations**, **hash table deletion**, and **dynamic array resizing**. For trees, we check BST order, heights, and balance factors across LL, RR, LR, and RL cases. For hash tables, we verify collision chains, tombstones, and lookup reachability past deleted slots. For dynamic arrays, we check size/capacity, copying on expansion, and the amortized cost of `append`. Examples use Python for illustration; the focus is test design and invariants to preserve.

## 1. Practice Goals and Approach

All three structures share a core theme: local mutations must preserve global relationships.

- Tree rotations rearrange links among a few nodes while preserving BST order and updating heights accurately.
- Hash table deletion turns a slot empty or into a tombstone without causing lookups to miss keys stored further down.
- Dynamic array resizing swaps backing storage when full while preserving the order and values of all existing elements.

A good test answers four questions:
1. What initial state is constructed?
2. Which operation is invoked?
3. What outcome is observed?
4. Which invariants are checked immediately afterward?

Do not check only the final outcome of a long sequence. Check after every step to pinpoint which exact operation corrupted the structure.

## 2. Example-Based Testing vs. Invariant Testing

**Example-based testing** checks the output for a specific scenario. For instance, inserting 30, 20, 10 into an AVL tree must yield root 20 after a right rotation.

**Invariant testing** checks that internal structure always satisfies required conditions. For example:
- Inorder traversal of a BST strictly increases if duplicate keys are disallowed.
- Each node's height equals 1 plus the maximum height of its two subtrees.
- AVL balance factors stay within `[-1, 1]`.
- Hash tables never halt lookup prematurely at a tombstone.
- Dynamic arrays always satisfy `0 <= size <= capacity`.

Both styles complement each other. Outputs can look right in a simple case even when an invariant is already broken and will only fail on a later operation.

## 3. AVL Tree Rotations: Invariants to Preserve

An AVL tree is a self-balancing binary search tree. For every node:

\[
balance(node)=height(left)-height(right).
\]

A valid AVL tree must satisfy:

1. Every key in the left subtree is smaller than the node's key.
2. Every key in the right subtree is larger than the node's key (assuming unique keys).
3. Node height equals `1 + max(height(left), height(right))`.
4. `|balance(node)| <= 1` at every node.
5. Every node links cleanly to its subtrees with no cycles or dropped nodes.

Rotations alter tree shape without changing inorder traversal. This gives a vital oracle: if the key set before and after rotation differs, or inorder is no longer sorted, the rotation is wrong.

## 4. Four Imbalance Cases: LL, RR, LR, and RL

After insertion or deletion, a node may lose balance. Four basic cases exist:

**LL — Left-Left:** node leans left and its left child is also left-heavy. Fixed with one right rotation.

~~~text
        z                 y
       /                 / \
      y       --->      x   z
     /
    x
~~~

**RR — Right-Right:** node leans right and its right child is also right-heavy. Fixed with one left rotation.

~~~text
    z                       y
     \                     / \
      y       --->        z   x
       \
        x
~~~

**LR — Left-Right:** node leans left while its left child is right-heavy. Rotate left at the left child, then rotate right at the node.

~~~text
        z                  z                 x
       /                  /                 / \
      y       --->       x       --->      y   z
       \                /
        x              y
~~~

**RL — Right-Left:** node leans right while its right child is left-heavy. Rotate right at the right child, then rotate left at the node.

~~~text
    z                    z                       x
     \                    \                     / \
      y       --->         x        --->        z   y
     /                      \
    x                        y
~~~

A minimal test suite must include all four cases. Testing only LL and RR misses bugs in double-rotation logic.

## 5. Implementing Right and Left Rotations

When rotating right at node `y`, left child `x` becomes the new subtree root. `x`'s right subtree becomes `y`'s left subtree. Height update order is critical: update the old node first, then the new root.

~~~python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 1


def height(node):
    return node.height if node is not None else 0


def update_height(node):
    node.height = 1 + max(height(node.left), height(node.right))


def rotate_right(y):
    x = y.left
    if x is None:
        raise ValueError("Right rotation requires a left child")

    transfer = x.right
    x.right = y
    y.left = transfer

    update_height(y)
    update_height(x)
    return x


def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("Left rotation requires a right child")

    transfer = y.left
    y.left = x
    x.right = transfer

    update_height(x)
    update_height(y)
    return y
~~~

Updating heights in reverse order causes the new root to read stale child heights and store corrupt metadata. Forgetting to reattach the root returned from `rotate` into the parent or tree root detaches the rotated subtree.

The rebalancing helper below applies single or double rotations after insertion. It shows how rotations connect to path updates; on deletion, you must similarly invoke `rebalance` from the deleted position's parent up to the root.

~~~python
def balance_factor(node):
    if node is None:
        return 0
    return height(node.left) - height(node.right)


def rebalance(node):
    update_height(node)
    balance = balance_factor(node)

    if balance > 1:
        if balance_factor(node.left) < 0:
            node.left = rotate_left(node.left)
        return rotate_right(node)

    if balance < -1:
        if balance_factor(node.right) > 0:
            node.right = rotate_right(node.right)
        return rotate_left(node)

    return node


def insert_avl(root, key):
    if root is None:
        return Node(key)
    if key < root.key:
        root.left = insert_avl(root.left, key)
    elif key > root.key:
        root.right = insert_avl(root.right, key)
    else:
        return root  # Convention: ignore duplicate keys.
    return rebalance(root)
~~~

## 6. Testing All Four Rotations with Small Cases

The following insertion sequences trigger all four cases:

| Case | Insertion Order | Root After Rebalance |
| --- | --- | ---: |
| LL | 30, 20, 10 | 20 |
| RR | 10, 20, 30 | 20 |
| LR | 30, 10, 20 | 20 |
| RL | 10, 30, 20 | 20 |

For each case, verify:
- Root has key 20.
- Inorder traversal is `[10, 20, 30]`.
- Every node has the right height.
- All balance factors sit within `[-1, 1]`.
- Node count remains 3.

For instance, if inorder looks right yet node 20 has height 1 instead of 2, the rotation looks visually fine while later rebalance operations will use stale metadata.

## 7. AVL Invariant Checker Function

The checker should recompute heights from child nodes rather than trusting stored `height` fields. Checking balance factors using stored metadata means a single height-update bug can fool both implementation and test.

~~~python
def validate_avl(root):
    seen = set()

    def visit(node, lower, upper):
        if node is None:
            return 0, []

        identity = id(node)
        if identity in seen:
            raise AssertionError("Cycle or shared node inside one tree")
        seen.add(identity)

        if lower is not None and not lower < node.key:
            raise AssertionError("BST lower-bound violation")
        if upper is not None and not node.key < upper:
            raise AssertionError("BST upper-bound violation")

        left_height, left_keys = visit(node.left, lower, node.key)
        right_height, right_keys = visit(node.right, node.key, upper)

        expected_height = 1 + max(left_height, right_height)
        if node.height != expected_height:
            raise AssertionError("Stored height is incorrect")

        if abs(left_height - right_height) > 1:
            raise AssertionError("AVL balance violation")

        return expected_height, left_keys + [node.key] + right_keys

    height_value, ordered_keys = visit(root, None, None)
    return height_value, ordered_keys
~~~

In trees with parent pointers, also verify bidirectional parent-child links. If the implementation allows duplicate keys, replace lower/upper conditions with the concrete duplicate rule, such as pushing equal keys to one side or storing a count per node.

All four insertion cases can run in one test. The validator recomputes heights from structure and checks stored metadata:

~~~python
rotation_cases = [
    [30, 20, 10],  # LL
    [10, 20, 30],  # RR
    [30, 10, 20],  # LR
    [10, 30, 20],  # RL
]

for sequence in rotation_cases:
    root = None
    for key in sequence:
        root = insert_avl(root, key)

    actual_height, ordered = validate_avl(root)
    assert root.key == 20
    assert ordered == [10, 20, 30]
    assert actual_height == 2
~~~

## 8. Testing Deletion in AVL Trees

Deleting a node can decrease heights along multiple ancestors, requiring a walk back up to the root to rebalance every affected node.

Cases to cover:
- Deleting a leaf.
- Deleting a node with one child.
- Deleting a node with two children.
- Deleting the root.
- Deleting a missing key.
- Deleting multiple keys consecutively to trigger multi-level rebalancing.
- Deletions triggering LL, RR, LR, or RL rotations.

After each deletion, compare inorder against a reference set with the same keys removed, and run `validate_avl`. Deleting only the root in a tiny tree does not prove multi-ancestor rebalancing works.

## 9. Hash Tables: Two Common Collision Strategies

Collisions occur when multiple keys map to the same bucket or initial probe slot.

Two common strategies:

**Separate chaining**
- Each bucket holds a list or substructure.
- Keys hashing to the same bucket sit in the same chain.
- Deleting an entry from one chain does not alter lookup paths for other buckets.

**Open addressing**
- All entries reside directly in the slot array.
- When the initial slot is taken, lookup probes subsequent slots along a probe sequence.
- Deletion must preserve reachability for keys placed later along that probe sequence.

Never apply the same deletion rule to both types. With chaining, unlinking a node is safe. With open addressing, resetting a slot to `EMPTY` can stop lookups too early.

## 10. Deletion in Separate Chaining

With chaining, lookup computes the bucket and traverses its chain to find the key. Deletion locates the entry in the chain and unlinks that node.

Test cases:
- Deleting the head node of a chain.
- Deleting a middle node of a chain.
- Deleting the tail node of a chain.
- Deleting the sole key in a bucket.
- Deleting a missing key.
- Multiple keys with the exact same hash.
- Deleting one key and confirming remaining keys in the chain stay reachable.

If chains are singly linked lists, deletion must track `previous`/`current`. Deleting the head must update the bucket head; forgetting leaves the old head reachable and the deleted entry seemingly present.

## 11. Deletion in Open Addressing: Why Tombstones Are Needed

In linear probing, lookup starts at `hash(key)` and steps sequentially until:
- Finding the key: return the result.
- Hitting an `EMPTY` slot never used: conclude the key does not exist.
- Hitting a `DELETED`/tombstone slot: continue probing, since the key may sit further ahead.

Suppose keys A, B, and C probe across slots 2, 3, and 4:

~~~text
Before deletion:
slot:   0  1  2  3  4  5
        .  .  A  B  C  .

Delete B:
slot:   0  1  2  X  4  5
        .  .  A  DEL C  .

Lookup C:
starts at 2 -> A -> DEL -> C
~~~

Turning slot 3 into `EMPTY` would stop C's lookup at slot 3 and report "not found" even though C sits at slot 4. A tombstone marks that the probe chain passed through this slot so lookups continue.

## 12. Lookup and Insert Must Handle Tombstones Correctly

Lookup rules:
- `EMPTY`: stop, key absent.
- `DELETED`: keep probing.
- `OCCUPIED` with matching key: found.
- `OCCUPIED` with different key: keep probing.

Insertion rules are subtler:
- Remember the first tombstone encountered for reuse.
- Still keep probing until hitting `EMPTY` or finding that exact key.
- Stopping at the first tombstone and inserting immediately can create duplicate entries if the same key sits further down.

Example:
~~~text
slot 2: key K
slot 3: DELETED
slot 4: key K? (if prior logic allowed duplicates)
~~~

A correct `insert(K)` must keep probing and find `K` at slot 4 before reusing the tombstone at slot 3.

## 13. Example: Linear-Probing Map with Tombstones

The following code illustrates a fixed-capacity hash map using linear probing. It does not auto-resize; its goal is clarifying `EMPTY` and `DELETED` semantics.

~~~python
_EMPTY = object()
_DELETED = object()


class LinearProbingMap:
    def __init__(self, capacity=8):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._slots = [_EMPTY] * capacity
        self._size = 0
        self._tombstones = 0

    def _find(self, key, for_insert=False):
        capacity = len(self._slots)
        first_deleted = None
        start = hash(key) % capacity

        for step in range(capacity):
            index = (start + step) % capacity
            slot = self._slots[index]

            if slot is _EMPTY:
                if for_insert and first_deleted is not None:
                    return first_deleted, False
                return index, False

            if slot is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            stored_key, _ = slot
            if stored_key == key:
                return index, True

        if for_insert and first_deleted is not None:
            return first_deleted, False
        return None, False

    def get(self, key, default=None):
        index, found = self._find(key)
        if not found:
            return default
        return self._slots[index][1]

    def put(self, key, value):
        index, found = self._find(key, for_insert=True)
        if index is None:
            raise OverflowError("hash table is full")

        if found:
            self._slots[index] = (key, value)
            return

        if self._slots[index] is _DELETED:
            self._tombstones -= 1
        self._slots[index] = (key, value)
        self._size += 1

    def delete(self, key):
        index, found = self._find(key)
        if not found:
            return False

        self._slots[index] = _DELETED
        self._size -= 1
        self._tombstones += 1
        return True

    def __len__(self):
        return self._size
~~~

In production implementations, resize or rehash when effective load factor gets high. Effective load factor can include tombstones: `(size + tombstones) / capacity`. Rehashing allocates a fresh table holding only live entries, clearing tombstones and shortening probe chains.

## 14. Test Cases for Hash Table Deletion

With capacity 8, integer keys 0 and 8 share the same starting bucket under modulo 8 in standard Python hashing for non-negative integers.

~~~python
table = LinearProbingMap(capacity=8)
table.put(0, "zero")
table.put(8, "eight")

assert table.get(0) == "zero"
assert table.get(8) == "eight"

assert table.delete(0) is True
assert table.get(0) is None
assert table.get(8) == "eight"

table.put(16, "sixteen")
assert table.get(8) == "eight"
assert table.get(16) == "sixteen"
assert len(table) == 2
~~~

Additional test cases:
- Deleting a missing key leaves `size` unchanged.
- Deleting the same key twice: first succeeds, second returns `false`.
- Re-inserting a deleted key.
- Inserting an existing key positioned after a tombstone; no duplicate created.
- Full table with no tombstones: insert reports full.
- Table with no `EMPTY` slots left but containing tombstones: insert reuses a tombstone.
- Multiple colliding keys, then deleting at the start, middle, and end of the probe chain.

## 15. Hash Table Invariants

For open addressing:
1. `size` equals the number of `OCCUPIED` slots.
2. `tombstones` equals the number of `DELETED` slots.
3. `size + tombstones` does not exceed `capacity`.
4. Every stored key is found by lookup along its probe sequence.
5. Lookup stops only at `EMPTY`, never at `DELETED`.
6. Insertion never creates two entries with the same key.
7. Rehashing preserves all live key/value pairs.

For separate chaining:
1. Every entry sits in the exact bucket dictated by the current hash.
2. Total nodes across all chains equal `size`.
3. No node appears twice or forms an unintended cycle.
4. Deleting a node never drops remaining nodes.
5. Rehashing redistributes all entries for the new capacity.

Verify invariants after every insert, update, delete, and rehash in tests. Specifically, do not check only `size`; looking up every live key is what catches broken probe chains.

## 16. Dynamic Array: Size vs. Capacity

A dynamic array has two quantities:
- `size`: number of current elements.
- `capacity`: number of allocated slots.

Core invariant:

\[
0\le size\le capacity.
\]

Valid elements reside in `[0, size)`. The region `[size, capacity)` consists of spare slots and must not be treated as valid data.

When appending:
- If `size < capacity`, write into slot `size` and increment `size`.
- If `size = capacity`, allocate a larger region, copy existing elements, then append.

If capacity grows by a factor `g > 1`, `append` is O(1) amortized. Any individual resize remains O(n) due to copying.

## 17. Capacity Expansion and Amortized Cost

A common strategy is doubling capacity:

~~~text
capacity: 4 -> 8 -> 16 -> 32 -> 64
size:     0 ... 4 ... 8 ... 16 ...
~~~

When `append` exceeds capacity:
1. Allocate a new buffer with larger capacity.
2. Copy `size` existing elements.
3. Swap the backing storage reference.
4. Write the new element and increment `size`.

With doubling, total copies across n appends are bounded by a geometric series:

\[
1+2+4+\cdots+2^k < 2n.
\]

Hence total cost of appending n elements is O(n), averaging O(1) amortized per append. That does not mean every append is O(1): an append triggering resize is O(n).

Growing capacity by a fixed increment, e.g., adding 10 slots, can make total copying O(n²). A larger growth factor `g` reduces resizes while leaving more unused slots; a smaller `g` saves capacity at the cost of more frequent copies.

## 18. Shrinking Capacity and Avoiding Thrashing

If an array shrinks capacity the moment `size` drops one slot below a threshold, and then immediately grows on the next append, it can copy back and forth repeatedly. This is thrashing.

A common hysteresis policy:
- Double capacity when `size == capacity`.
- Shrink capacity only when `size <= capacity / 4`.
- When shrinking, halve capacity, but never below a minimum capacity.

The gap between growth and shrink thresholds prevents repeated resizing when `size` oscillates near a boundary.

Not all dynamic arrays shrink automatically. Many libraries only grow capacity and retain memory after `pop` to speed up future appends. Check the container's contract rather than assuming `pop` frees memory immediately.

## 19. DynamicArray Example and Boundary Tests

~~~python
class DynamicArray:
    MIN_CAPACITY = 4

    def __init__(self):
        self._data = [None] * self.MIN_CAPACITY
        self._size = 0

    @property
    def size(self):
        return self._size

    @property
    def capacity(self):
        return len(self._data)

    def append(self, value):
        if self._size == self.capacity:
            new_capacity = max(self.MIN_CAPACITY, self.capacity * 2)
            new_data = [None] * new_capacity
            for index in range(self._size):
                new_data[index] = self._data[index]
            self._data = new_data

        self._data[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty array")

        self._size -= 1
        value = self._data[self._size]
        self._data[self._size] = None

        if (
            self.capacity > self.MIN_CAPACITY
            and self._size <= self.capacity // 4
        ):
            new_capacity = max(
                self.MIN_CAPACITY,
                self.capacity // 2,
            )
            self._data = self._data[:new_capacity]

        return value

    def __getitem__(self, index):
        if index < 0:
            index += self._size
        if not 0 <= index < self._size:
            raise IndexError("array index out of range")
        return self._data[index]


array = DynamicArray()
for value in range(5):
    array.append(value)

assert array.size == 5
assert array.capacity == 8
assert [array[i] for i in range(array.size)] == [0, 1, 2, 3, 4]

assert array.pop() == 4
assert array.pop() == 3
assert array.pop() == 2
assert array.size == 2
assert array.capacity == 4
assert [array[i] for i in range(array.size)] == [0, 1]
~~~

This example uses minimum capacity 4 and shrinks when `size <= capacity / 4`. Slots beyond `size` are set to `None` to release references to old objects so the garbage collector can reclaim them if unreferenced elsewhere. `None` remains a valid element inside active slots; `size` determines which slots hold live data.

## 20. Test Matrix, Differential Testing, and Self-Check Questions

### Test Case Matrix

| Structure | Normal Cases | Edge Cases | Invariants to Check |
| --- | --- | --- | --- |
| AVL rotation | LL, RR, LR, RL | empty tree, single node, rotation missing child | BST order, height, balance, node count |
| AVL delete | deleting leaf and two-child node | deleting root, missing key, multi-level rebalance | Inorder, height, balance |
| Hash chaining | insert/lookup/delete in chain | delete head, middle, tail, empty bucket | Total entries, chain links |
| Hash open addressing | collisions and lookup | tombstone at probe start, full table, re-insertion | Lookup all live keys, size, tombstone count |
| Dynamic array | normal append/pop | capacity just full, empty, shrink threshold | `size`, `capacity`, element order |

### Differential Testing

For AVL, use a `set` or sorted list as a reference model: after every insert/delete, compare inorder against the sorted reference keys.

For hash maps, use a standard `dict` as an oracle: after every put/delete, compare `get` results and element counts. Construct keys with matching hashes to force collisions instead of relying solely on uniformly spread keys.

For dynamic arrays, use a Python list as an oracle: run the same `append`/`pop`/`get` sequence and compare `size` and every element. Track `capacity` separately to confirm resizing happens at exact thresholds.

Property-based testing can generate random operation sequences, using a fixed seed to reproduce failures. When a long sequence fails, shrink it to the smallest sequence reproducing the bug.

### Self-Check Questions

1. Why must tree rotations preserve inorder traversal?
2. Which rotations fix LL and RR?
3. How many rotations do LR and RL require, and in what order?
4. Why must the old node's height be updated before the new root's height after rotation?
5. Why is checking BST ordering alone insufficient to prove a valid AVL tree?
6. How does deletion in separate chaining differ from deletion in open addressing?
7. Why can deleted slots not be set directly to `EMPTY` in linear probing?
8. How must lookup handle tombstones?
9. Why must insert keep probing after hitting a tombstone?
10. How should effective load factor account for tombstones?
11. What is the `size` and `capacity` invariant of a dynamic array?
12. Why does doubling give O(1) amortized `append` while an individual `append` can still cost O(n)?
13. Why can growing capacity by a fixed increment produce O(n²) total cost?
14. What phenomenon does hysteresis prevent during grow/shrink?
15. Why is differential testing against a reference structure valuable?
16. Which cases must be present in a test suite before trusting an implementation?

**Takeaways:** Tree tests must verify BST ordering, heights, and balance factors after LL, RR, LR, RL, and deletion. Open-addressing deletion needs tombstones so lookups continue past deleted slots; insertions must keep probing to avoid duplicates. Dynamic arrays must keep `0 <= size <= capacity`, copy all elements on expansion, and use hysteresis thresholds if shrinking is supported. Combine example cases, per-operation invariant checks, and differential/property-based testing to expose structural bugs.
