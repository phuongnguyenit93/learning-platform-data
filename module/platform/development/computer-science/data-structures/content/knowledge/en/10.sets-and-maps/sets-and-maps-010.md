# Implementing a Set or Map Using Arrays, Linked Lists, Hash Tables, and Trees

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, two very common data types are **sets** and **maps (dictionaries)**. A set answers "does an element belong to the collection?"; a map answers "what value is associated with this key?". Both can be implemented using arrays, linked lists, hash tables, or trees. **Having the same interface does not mean having the same operation costs.**

This lesson belongs to the **Sets and Maps** chapter, guiding you to build those representations from fundamental data structures, identify invariants to preserve, and compare time/space complexity. The content also connects to dynamic arrays, stacks, queues, heaps, and graphs: choosing the right storage structure helps algorithms built on them meet performance and correctness requirements.

## 1. First, Distinguish the ADT from the Implementation

An **Abstract Data Type (ADT)** describes the operations and outcomes a user may request. It **does not** mandate whether arrays or pointers live inside.

### 1.1. Set — Collection of Unique Elements

A set holds elements **distinct under the data type's equality relation**. A minimal interface includes:

| Operation | Meaning |
|---|---|
| `add(x)` | Ensure `x` belongs to the set. If an element equal to `x` already exists, do not create a duplicate. |
| `contains(x)` | Return whether an element equal to `x` is in the set. |
| `remove(x)` | Remove `x` if present; the API must specify behavior if absent. |
| `size()` | Return the number of distinct elements. |
| `iterate()` | Traverse elements according to any ordering rule promised by the API (if any). |

Example:

```text
add(7), add(2), add(7), add(5)

Logical contents of set = {2, 5, 7}
size = 3
contains(7) = true
contains(9) = false
```

A set is **not** a multiset (*bag*). In a multiset, a value can have a count greater than one; this lesson uses **duplicate-free** semantics.

### 1.2. Map — Mapping Unique Keys to Values

A map stores `(key, value)` pairs with the condition that **each key maps to only one value at a time**.

| Operation | Meaning |
|---|---|
| `put(k, v)` / `set(k, v)` | If key `k` already exists, update value; otherwise insert a new pair. |
| `get(k)` | Read the value corresponding to `k`; the API must specify behavior when missing. |
| `contains_key(k)` | Check whether a key exists. |
| `remove(k)` | Delete the pair with key `k`. |
| `items()` / `keys()` | Iterate pairs/keys. |

Example:

```text
put("A", 10)
put("B", 20)
put("A", 30)

Current map:
"A" → 30
"B" → 20

size = 2, not 3.
```

Values may repeat, yet **keys must be unique**. A map can perfectly well hold `{"A": 10, "B": 10}`.

### 1.3. Can We Build a Set from a Map and Vice Versa?

A common way to build a set is using a map where **the key is the set element**, and the value is merely a presence marker:

```text
Set.add(x)         ↔ Map.put(x, PRESENT)
Set.contains(x)    ↔ Map.contains_key(x)
Set.remove(x)      ↔ Map.remove(x)
```

Python example:

```python
class SetFromMap:
    def __init__(self):
        self._data = {}

    def add(self, item):
        self._data[item] = True

    def contains(self, item):
        return item in self._data

    def discard(self, item):
        self._data.pop(item, None)

    def __len__(self):
        return len(self._data)


s = SetFromMap()
s.add("red")
s.add("red")
s.add("blue")

assert len(s) == 2
assert s.contains("red")
```

This example is **built on Python's map**, not a hash table from scratch. It shows that the **Set ADT** can be represented via the **Map ADT**. Conversely, if you need a map with distinct values, a plain set provides no key → value association; you must store pairs and define lookup logic by key.

## 2. Common Invariants: Key Equality and No Duplicates

Whether using an array or a tree, a correct set/map must preserve:

1. **Uniqueness:** each set element or map key appears only once under the structure's equality relation.
2. **Query consistency:** after `put(k,v)`, `get(k)` returns `v`, unless a subsequent update/delete occurs.
3. **Accurate size:** adding an existing key does not increase `size`; removing a nonexistent key does not decrease `size`.
4. **Representation validity:** indices, links, buckets, or tree edges satisfy the structure's specific rules.
5. **Stable equality rule:** how "two keys are the same" is determined matches the search mechanism in use.

### 2.1. Three Kinds of Relations Used to Identify Keys

- **Linear search:** requires only an appropriate `==` equality relation.
- **Binary search or BST:** requires a **consistent ordering comparison**; two keys are deemed equivalent when the comparator treats them as equal per specification.
- **Hash table:** requires a **hash function** and a consistent equality relation: if `a == b` then `hash(a) == hash(b)` is mandatory. The converse need not hold; two distinct keys may share a hash.

In Python, `dict` keys and `set` elements must generally be **hashable**. `list` cannot be used directly as a `dict` key because it is mutable and unhashable; `tuple` is hashable only when its relevant elements are also hashable.

**Do not mutate data determining hash or equality of a key while it resides in a hash table.** In a search tree, do not arbitrarily mutate fields determining sort order while the node stays in the tree. Both can break searchability even though the object remains referenced elsewhere.

## 3. Implementing with an Unsorted Array

The simplest way to implement a map is storing a list of `(key, value)` pairs with no ordering by key.

```text
Index:      0           1           2
         ┌─────────┬─────────┬─────────┐
entries: │ A → 10  │ C → 30  │ B → 20  │
         └─────────┴─────────┴─────────┘
```

To find `"B"`, scan from the beginning, comparing keys in each element. To insert `"D"`, first verify **no `"D"` key exists** before appending the new pair.

### 3.1. Why Isn't `put` Automatically O(1)?

A dynamic array has O(1) amortized `append` under a geometric capacity-growth model. However, a map cannot blindly append a new pair: if that key already exists, it must **update** rather than create a duplicate.

Without a secondary index, checking whether the key exists typically takes **O(n)**. Thus, general `put` takes O(n) worst-case, even when the final append is O(1) amortized.

Distinguish:

- **Appending a pair guaranteed not to exist yet:** O(1) amortized to append to the dynamic array.
- **General `put` preserving key uniqueness:** O(n) because it must search first.
- **`get` and `contains_key`:** O(n) when unsorted.
- **`remove` by key:** O(n) to find, then depending on removal method it may shift elements.

### 3.2. Fast Deletion Using the Last Element

If the map **does not commit to an iteration order**, once index `i` of the pair to remove is found, we can move the last pair into `i` and pop the final slot. Deletion at a known index takes O(1) in a dynamic array; finding the key remains O(n).

If the map must preserve **insertion order**, swap-with-last breaks that rule. Removing at index `i` then must shift subsequent pairs: O(n).

### 3.3. Complete Python Implementation

```python
class UnsortedArrayMap:
    """Map over an unsorted dynamic array; no iteration order promised."""

    def __init__(self):
        self._entries = []

    def _index_of(self, key):
        for i, (existing, _) in enumerate(self._entries):
            if existing == key:
                return i
        return -1

    def put(self, key, value):
        i = self._index_of(key)
        if i == -1:
            self._entries.append((key, value))
        else:
            self._entries[i] = (key, value)

    def get(self, key):
        i = self._index_of(key)
        if i == -1:
            raise KeyError(key)
        return self._entries[i][1]

    def contains_key(self, key):
        return self._index_of(key) != -1

    def remove(self, key):
        i = self._index_of(key)
        if i == -1:
            raise KeyError(key)
        old = self._entries[i][1]
        self._entries[i] = self._entries[-1]
        self._entries.pop()
        return old

    def __len__(self):
        return len(self._entries)

    def items(self):
        return iter(self._entries)


m = UnsortedArrayMap()
m.put("A", 10)
m.put("C", 30)
m.put("A", 11)  # Update, does not increase size.

assert len(m) == 2
assert m.get("A") == 11
assert not m.contains_key("B")
assert m.remove("C") == 30
assert len(m) == 1
```

**Pros:** very easy to implement, uses contiguous array storage, needs neither hashing nor ordering comparison. **Cons:** key queries are linear. For a handful of elements, a short linear scan can outperform complex structures with heavy overhead; benchmark if data is small and stable.

## 4. Implementing with a Sorted Array

We can keep pairs **sorted by key**:

```text
Index:      0           1           2
         ┌─────────┬─────────┬─────────┐
entries: │ A → 10  │ B → 20  │ C → 30  │
         └─────────┴─────────┴─────────┘
             ascending keys A < B < C
```

Invariant: for all consecutive positions in the array, `key[i] <= key[i+1]` under the chosen order, and **no two keys are equivalent**.

Thanks to the sorted invariant, `get` and `contains_key` can use **binary search** in O(log n). However, inserting a new key in the middle must **shift elements** to keep order, so `put` and `remove` can take O(n).

### 4.1. Insertion Position via Lower Bound

Use `bisect_left` to find the first index whose key is not less than `key`. If the key at that index equals the target key, update; otherwise insert at that exact position.

In Python, the example below uses **two parallel arrays**: `_keys[i]` corresponds to `_values[i]`. Both arrays must **always change consistently**.

```python
from bisect import bisect_left


class SortedArrayMap:
    """Keys must have a consistent total order, e.g., int or str."""

    def __init__(self):
        self._keys = []
        self._values = []

    def _position(self, key):
        return bisect_left(self._keys, key)

    def put(self, key, value):
        i = self._position(key)
        if i < len(self._keys) and self._keys[i] == key:
            self._values[i] = value
        else:
            self._keys.insert(i, key)
            self._values.insert(i, value)

    def get(self, key):
        i = self._position(key)
        if i >= len(self._keys) or self._keys[i] != key:
            raise KeyError(key)
        return self._values[i]

    def contains_key(self, key):
        i = self._position(key)
        return i < len(self._keys) and self._keys[i] == key

    def remove(self, key):
        i = self._position(key)
        if i >= len(self._keys) or self._keys[i] != key:
            raise KeyError(key)
        self._keys.pop(i)
        return self._values.pop(i)

    def items(self):
        return zip(self._keys, self._values)

    def __len__(self):
        return len(self._keys)


m = SortedArrayMap()
for key, value in [("C", 30), ("A", 10), ("B", 20)]:
    m.put(key, value)

assert list(m.items()) == [("A", 10), ("B", 20), ("C", 30)]
assert m.get("B") == 20
m.put("B", 25)
assert m.get("B") == 25
assert len(m) == 3
```

The code uses parallel structures to illustrate the invariant. In systems where errors could occur between the two update steps, handle **atomic updates or rollback**, avoiding a state where `_keys` changed while `_values` did not. Storing pairs in a single array is also an option; cost principles are similar.

### 4.2. Range Queries

A sorted array fits well when finding keys in `[lo, hi]`. Use two boundary searches, then iterate the `k` consecutive elements:

```python
from bisect import bisect_left, bisect_right

scores = [42, 50, 60, 60, 72, 80, 95]
lo = bisect_left(scores, 60)
hi = bisect_right(scores, 80)

assert scores[lo:hi] == [60, 60, 72, 80]
```

If the output has `k` elements, time complexity is **O(log n + k)**, plus O(k) space if copying the slice. In a map, keys are unique; the same mechanism applies to iterate pairs whose keys lie in the range.

### 4.3. When Is a Sorted Array Advantageous?

If data is **built once** and then queried heavily, paying **O(n log n)** to sort initially can pay off. If inserting arbitrary keys one by one into a sorted array, n insertions total can take **Θ(n²)** due to repeated shifting. When data arrives in batches, gather and sort/merge to reduce shifting work.

A sorted array also supports reading the **minimum and maximum keys** at its two ends in O(1), provided the array is non-empty and ordering is maintained.

## 5. Implementing with a Linked List

A map can also use a **singly linked list** storing `(key, value, next)` nodes:

```text
head
 │
 ▼
[A → 10 | next] ───► [C → 30 | next] ───► [B → 20 | None]
```

If the list is unsorted, finding a key must follow `next` across nodes, **O(n)** worst-case.

### 5.1. O(1) Head Insertion, Yet General `put` Is Still O(n)

When **certain the key does not exist yet**, we can allocate a new node pointing to `head` and update `head` in O(1) under a constant-time node-allocation model. However, a map must guarantee unique keys. If we do not know whether the key exists, an O(n) scan is still needed to decide whether to **update an existing node or insert a new node**.

For a set as well: adding `x` without checking if `x` is already present can leave duplicates in the collection, breaking the invariant.

### 5.2. Simple Map Implementation Using a Linked List

```python
from dataclasses import dataclass


@dataclass
class EntryNode:
    key: object
    value: object
    next: "EntryNode | None" = None


class LinkedMap:
    def __init__(self):
        self._head = None
        self._size = 0

    def put(self, key, value):
        node = self._head
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next

        self._head = EntryNode(key, value, self._head)
        self._size += 1

    def get(self, key):
        node = self._head
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        raise KeyError(key)

    def remove(self, key):
        prev = None
        node = self._head
        while node is not None:
            if node.key == key:
                if prev is None:
                    self._head = node.next
                else:
                    prev.next = node.next
                self._size -= 1
                return node.value
            prev, node = node, node.next
        raise KeyError(key)

    def items(self):
        node = self._head
        while node is not None:
            yield node.key, node.value
            node = node.next

    def __len__(self):
        return self._size


m = LinkedMap()
m.put("B", 20)
m.put("A", 10)
m.put("A", 11)

assert m.get("A") == 11
assert len(m) == 2
assert m.remove("B") == 20
assert list(m.items()) == [("A", 11)]
```

In the example, new keys are inserted at the head so iteration order is **reverse of insertion order**, not key order. To keep insertion order, maintain `tail` to append in O(1) once key absence is verified; checking absence remains O(n).

### 5.3. When Is a Linked List Reasonable?

- Small dataset, few queries, simple implementation needed without relying on hash functions.
- Need to retain node references and frequently relink around a known node.
- Used as a **bucket** in a hash table handling collisions via chaining.

Linked lists avoid shifting many elements like arrays on insert/delete, yet carry pointer/node-allocation overhead, typically worse memory locality, and **key lookup remains O(n)** without a secondary index structure.

## 6. Implementing with a Hash Table

A **hash table** uses `hash(key)` to locate a slot or group of slots (*buckets*) where the key can be stored. Instead of scanning all `n` keys, we try to jump directly to a small region to inspect.

Example using `m = 5` buckets and index:

\[
\operatorname{bucket}(k) = \operatorname{hash}(k) \bmod m.
\]

Two keys may produce the **same bucket index**; this is a **hash collision**. A correct hash table must handle collisions and check **actual key equality**, not merely compare hash codes.

### 6.1. Separate Chaining: Each Bucket Holds a List

```text
                    hash(key) mod m
                            │
                            ▼
Buckets:
0  ──► [B → 20] ──► [G → 70] ──► None
1  ──► None
2  ──► [A → 10] ──► None
3  ──► [C → 30] ──► None
4  ──► [D → 40] ──► [I → 90] ──► None
```

If two keys fall into bucket 0, we only search bucket 0. Under a uniform hashing model with **load factor** kept at an appropriate level, buckets stay short on average, so search/insert/delete generally take **O(1) expected time**.

Load factor:

\[
\alpha = \frac{n}{m},
\]

where `n` is the number of stored pairs and `m` is the number of buckets. As `n` grows while `m` stays fixed, average elements per bucket rise and lookups gradually slow down.

**Expected O(1) is not a worst-case guarantee.** If many keys land in one bucket, that bucket can hold `n` elements and searching it takes O(n).

### 6.2. When Is Rehashing Needed?

A hash table usually **increases its bucket count** when load exceeds a threshold. For instance, when `(n+1)/m > 0.75`:

1. Allocate a new larger bucket array.
2. Compute new bucket indices for every existing pair.
3. Move each pair into its corresponding bucket.
4. Replace the active bucket table.

Each rehash can take **O(n)** time and O(n) temporary space. Yet with a geometric capacity-growth strategy and good expected hashing assumptions, building the table via repeated insertions can achieve **O(n) total expected time**; `put` is regarded as **O(1) expected amortized**.

**Distinguish two cost sources:** expanding the table fixes overloaded buckets, whereas a poor hash function or adversarial colliding keys can still leave operations O(n) even in a very roomy table.

### 6.3. Simple Hash Map Implementation in Python

The following example manages buckets using `list`s of `(key, value)` pairs. That is **separate chaining using small bucket lists**; replacing each bucket's small array with a linked list does not alter the hashing/collision principle. The `hash` function is Python's built-in mechanism; the focus here is **hash table organization**, not inventing byte-level hash algorithms.

```python
class ChainedHashMap:
    def __init__(self, capacity=4):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._buckets = [[] for _ in range(capacity)]
        self._size = 0

    def _bucket_index(self, key):
        return hash(key) % len(self._buckets)

    def _resize(self, new_capacity):
        old_buckets = self._buckets
        self._buckets = [[] for _ in range(new_capacity)]

        for bucket in old_buckets:
            for key, value in bucket:
                i = self._bucket_index(key)
                self._buckets[i].append((key, value))

    def put(self, key, value):
        i = self._bucket_index(key)
        bucket = self._buckets[i]

        # Search for existing key first; updates do not increase size.
        for j, (existing, _) in enumerate(bucket):
            if existing == key:
                bucket[j] = (key, value)
                return

        # Expand only when about to insert a genuinely new key.
        if (self._size + 1) * 4 > len(self._buckets) * 3:
            self._resize(2 * len(self._buckets))
            i = self._bucket_index(key)

        self._buckets[i].append((key, value))
        self._size += 1

    def get(self, key):
        i = self._bucket_index(key)
        for existing, value in self._buckets[i]:
            if existing == key:
                return value
        raise KeyError(key)

    def contains_key(self, key):
        i = self._bucket_index(key)
        return any(k == key for k, _ in self._buckets[i])

    def remove(self, key):
        i = self._bucket_index(key)
        bucket = self._buckets[i]
        for j, (existing, value) in enumerate(bucket):
            if existing == key:
                bucket.pop(j)
                self._size -= 1
                return value
        raise KeyError(key)

    def items(self):
        for bucket in self._buckets:
            for pair in bucket:
                yield pair

    def __len__(self):
        return self._size


m = ChainedHashMap()
for key, value in [("A", 1), ("B", 2), ("C", 3), ("D", 4)]:
    m.put(key, value)

m.put("B", 20)
assert m.get("B") == 20
assert len(m) == 4
assert m.contains_key("D")
assert m.remove("A") == 1
assert len(m) == 3
```

Note that this is **educational code**, not a replacement for the standard library's optimized `dict`. This implementation does not handle concurrency, memory limits, shrinking policies, hash flooding, or iterator invalidation on modification; production implementation details are substantially more complex.

**Correctness condition:** while a key is stored, the hash value and equality relation used to select its bucket must stay stable. If `hash(key)` changes after insertion, `get(key)` may inspect the new bucket and miss the entry sitting in the old bucket.

### 6.4. Open Addressing: Every Element Resides in the Slot Array

An alternative to chaining is **open addressing**: all `(key, value)` pairs live directly inside slots of a single bucket array.

When the initial hashed slot is occupied by another key, we check subsequent slots along a **probe sequence**. For instance, with linear probing:

```text
Start index = hash(key) % m
If slot holds a different key:
    try (index + 1) % m
    try (index + 2) % m
    ...
```

Other techniques include quadratic probing or double hashing; each has specific requirements so the probe sequence covers needed slots.

Three slot states must be distinguished:

- **EMPTY:** never held an element along the probe path.
- **OCCUPIED:** currently holds a valid pair.
- **DELETED (tombstone):** deleted, yet must still allow subsequent lookups to probe past this position.

Resetting a deleted slot directly to EMPTY in a simple probing model can make keys further along the probe sequence **unreachable**, even though they remain in the table. There are shift-based deletion algorithms, though they must be proven to preserve probe-chain correctness.

With open addressing, load factor generally needs to stay **strictly less than 1** and low enough for good probe times. As the table fills, search/insert may require many probes; cost depends heavily on hash policy, key distribution, and load factor.

### 6.5. Set via Hash Map

A hash set can use the exact same hash table idea above while storing only **keys**, or storing a shared marker value for every key:

```python
hash_set = set()
hash_set.add("A")
hash_set.add("B")
hash_set.add("A")

assert hash_set == {"A", "B"}
assert "A" in hash_set
```

`set` and `dict` have related semantics, yet **you must not infer they share the exact same internal structure across all languages and versions**. Concrete implementations may employ distinct hash table strategies and optimizations.

## 7. Implementing with a Binary Search Tree (BST)

A **binary search tree** stores one `(key, value)` pair per node; every key in the left subtree is **less than** the node's key, and every key in the right subtree is **greater than** the node's key, under the defined comparison order.

```text
                [M → 13]
                /      \
           [F → 6]    [T → 20]
           /    \      /    \
        [B]    [J]   [P]    [Z]
```

The BST invariant eliminates half the **search direction** at each node: if target key is less than node key, go left; if greater, go right; if equal, return value.

However, a plain BST **does not guarantee halving the node count** at every step. Performance depends on tree **height `h`**, not just node count `n`.

### 7.1. Search, Insert, Update

Pseudocode:

```text
get(root, key):
    node = root
    while node != None:
        if key == node.key:
            return node.value
        if key < node.key:
            node = node.left
        else:
            node = node.right
    report missing key

put(root, key, value):
    Walk from root comparing keys.
    If a node key matches key: update value.
    If reaching an empty child slot: insert new node there.
```

For a tree of height `h`, key-based search/insert takes **O(h+1)** time under an O(1) comparison model. If the tree is balanced, `h = O(log n)`. If the tree degenerates into a straight chain, `h = Θ(n)`.

### 7.2. Python Code Illustrating an Unbalanced BST

```python
from dataclasses import dataclass


@dataclass
class BSTNode:
    key: int
    value: object
    left: "BSTNode | None" = None
    right: "BSTNode | None" = None


class BasicBSTMap:
    def __init__(self):
        self._root = None
        self._size = 0

    def put(self, key, value):
        if self._root is None:
            self._root = BSTNode(key, value)
            self._size = 1
            return

        node = self._root
        while True:
            if key == node.key:
                node.value = value
                return
            if key < node.key:
                if node.left is None:
                    node.left = BSTNode(key, value)
                    break
                node = node.left
            else:
                if node.right is None:
                    node.right = BSTNode(key, value)
                    break
                node = node.right
        self._size += 1

    def get(self, key):
        node = self._root
        while node is not None:
            if key == node.key:
                return node.value
            node = node.left if key < node.key else node.right
        raise KeyError(key)

    def items_sorted(self):
        # Iterative inorder traversal.
        pending = []
        node = self._root
        while pending or node is not None:
            while node is not None:
                pending.append(node)
                node = node.left
            node = pending.pop()
            yield node.key, node.value
            node = node.right

    def __len__(self):
        return self._size


m = BasicBSTMap()
for key in [7, 3, 9, 1, 5]:
    m.put(key, key * 10)

assert m.get(5) == 50
assert list(m.items_sorted()) == [
    (1, 10), (3, 30), (5, 50), (7, 70), (9, 90)
]
```

This code intentionally **does not** implement BST deletion and is **not self-balancing**. Inserting `1, 2, 3, 4, 5` in ascending order turns the tree into a right-leaning chain of five nodes; inserting `n` sorted keys this way can take **Θ(n²)** total time. Never attach an O(log n) bound to a plain BST without discussing balance.

### 7.3. Node Deletion in a BST

Deleting a key from a BST must maintain the ordering relationship between left and right subtrees. There are three basic cases:

1. **Leaf node:** remove the link from parent to that node.
2. **Node with one child:** link the parent directly to the single child.
3. **Node with two children:** replace the node appropriately, typically with its **inorder successor** (smallest key in the right subtree) or predecessor, then handle the old position.

The cost of locating the node and its replacement depends on `h`; updating a few individual links may be O(1), yet **the entire delete operation is O(h)**, excluding rebalancing work if using a balanced tree.

### 7.4. AVL and Red–Black Trees

To prevent height from growing linearly, use a **self-balancing search tree** such as an AVL or red–black tree. They maintain extra invariants involving node height or color and perform **rotations/recoloring** after certain insertions/deletions.

With a suitable self-balancing tree:

- Lookup by key: **O(log n)** worst-case.
- Insert/update by key: **O(log n)** worst-case.
- Delete by key: **O(log n)** worst-case.
- Inorder traversal: **O(n)** to emit all `n` pairs.
- Range query returning `k` matching keys: **O(log n + k)** with appropriate pruned traversal.
- Space: **O(n)**, covering node data and balancing/link metadata.

Trees do not require a hash function, but do require a consistent **ordering comparison**. If keys only support hashing without a suitable order, a BST cannot be applied directly as an ordered map.

## 8. Big-O Summary Table

Assumptions:

- `n` stored keys; key comparisons and hashes are treated as O(1).
- Arrays use reasonable dynamic buffers; the "unsorted" column has no external index.
- "Linked list" is an unsorted list with `head`.
- Hash tables have good hash distribution and appropriate load factors; expected bounds are not absolute guarantees.
- "Balanced tree" is a search tree of height O(log n).
- `k` is the number of elements returned in a range query.

| Operation | Unsorted array | Sorted array | Linked list | Hash table | Balanced BST |
|---|---:|---:|---:|---:|---:|
| `contains/get` by key | O(n) | O(log n) | O(n) | **O(1) expected**, O(n) worst-case | **O(log n)** |
| `put` new key, enforcing uniqueness | O(n) must check | O(n) shifting | O(n) must check | **O(1) expected amortized** | **O(log n)** |
| Update `value` of existing key | O(n) search | O(log n) search | O(n) search | O(1) expected | O(log n) |
| `remove` by key | O(n) search; O(1) swap possible after | O(n) including shifting | O(n) find previous node | O(1) expected | O(log n) |
| Read min/max key | O(n) | O(1) when non-empty | O(n) | O(n) | O(log n), or O(1) if tracking extrema |
| Iterate all | O(n), not in key order | O(n), **in key order** | O(n), by link | O(n+m) over buckets, no sorted key guarantee | O(n), **inorder by key** |
| Range query, emit `k` results | O(n+k) | O(log n + k) | O(n+k) | O(n+m+k) if scanning buckets | O(log n + k) |
| Storage space | O(n) | O(n) | O(n) | O(n+m), usually O(n) when `m=Θ(n)` | O(n) |

**Note on hash table `iterate`:** in chaining, scanning across all `m` buckets—even with only `n` elements—can have complexity **O(m+n)**. When maintaining reasonable load with `m = Θ(n)`, this bound reduces to O(n). If a table retains huge numbers of empty buckets after deletions, `m` can greatly exceed `n`; account for the actual bucket count.

**Note on key ranges:** in an unsorted array or linked list, traversing `n` elements and checking the range takes O(n) scan work plus O(k) output work. Hash tables do not keep keys sorted so they generally must scan the table; trees and sorted arrays can jump to the relevant region and avoid reading every key.

### 8.1. Comparison with Unbalanced BSTs

For a BST **without balance guarantees**, replace every O(log n) in the tree column with **O(h)** where `h` is tree height. Worst-case `h = Θ(n)`, so `get/put/remove` can all be O(n); key ranges can take O(h+k).

The difference between a **tree shape** and a **balance invariant** is central: a tree that looks "branching in two" does not mean every root-to-leaf path is short.

### 8.2. "Expected" and "Amortized" Are Two Different Analyses

- **Expected:** averaged under randomness/hash-distribution or input-distribution assumptions. Hash tables have O(1) expected operations **if** hash/load-factor assumptions hold.
- **Amortized:** averages total work over a **sequence of operations**; e.g., an O(n) rehash occurs increasingly rarely as bucket counts grow geometrically, so resizing cost spread over many insertions is O(1) amortized.

A hash map's `put` can rely on both good distribution (**expected**) and geometric resizing (**amortized**). Do not call every `put` unconditionally O(1) in the worst case.

## 9. Memory, Locality, and Overhead

Space Big-O of these structures is typically O(n), yet **actual constant factors** and memory locality can differ substantially.

### 9.1. Arrays

Arrays store data or references in a contiguous buffer. Typical advantages:

- Low per-element metadata.
- O(1) indexed access.
- Sequential traversal usually has good **spatial locality**, especially when values are stored inline.
- Can be preallocated when size is known.

Drawbacks are shifting elements on mid-array insertions/deletions and occasional buffer reallocation when capacity runs out.

### 9.2. Linked Lists

Each node requires a `next` pointer (plus `prev` if doubly linked), and possibly object headers and allocator overhead. Because nodes can scatter across memory, traversal follows pointers (*pointer chasing*) and may incur frequent cache misses.

In return, once holding a pointer to the exact spot, inserting/deleting by relinking can be O(1) without shifting other nodes. That does not automatically make `get(key)` O(1).

### 9.3. Hash Tables

Hash tables have a bucket array and usually empty slots to keep load factor low. Chaining adds nodes or bucket lists; open addressing reserves empty or tombstone slots for probing.

In exchange for memory cost, exact key lookup is typically very fast with a good hash. Resizing steps may temporarily hold both old and new tables, raising **peak memory**.

### 9.4. Trees

BSTs have left/right pointers, possibly parent pointers, height, color, or subtree-size fields. Balanced trees maintain such metadata to keep height O(log n).

Following tree nodes may have worse locality than contiguous arrays, yet lets you maintain key order while updating without shifting the entire array. Per-node auxiliary memory and rotation costs are an intentional trade-off.

## 10. One Problem, Different Choices

### 10.1. Blocked Access ID List

Main requirements: check whether `id` belongs to the set, frequently add/remove IDs, no need to print in sorted key order.

**Usually suitable choice:** hash set.

```python
blocked_ids = {"U01", "U07", "U09"}
blocked_ids.add("U12")
assert "U07" in blocked_ids
blocked_ids.discard("U01")
```

Expected key lookup is fast without shifting elements like a sorted array. If the number of IDs is tiny, a small array may suffice and be simpler; balance memory/overhead costs.

### 10.2. Student ID → Profile Directory

Requirements: constant `get(student_id)`, profile updates by ID, rarely needing ordering.

**Usually suitable choice:** hash map/dictionary. If needing to export a list **sorted by ID**, sort keys at export time or also use an order-maintaining structure.

```python
students = {
    "S003": {"name": "An"},
    "S001": {"name": "Bình"},
}
assert students["S003"]["name"] == "An"

for sid in sorted(students):
    print(sid, students[sid]["name"])
```

In modern Python, `dict` preserves **insertion order** during iteration, yet **does not automatically sort by key**. Insertion-order preservation does not turn `dict` into an ordered search tree.

### 10.3. Price Table Requiring Frequent Range Queries

Requirements: "list price codes in range `[p_min, p_max]`", get min/max price, relatively frequent additions/deletions.

**Choices:** sorted array if updates are rare and range reads are frequent; **balanced search tree** if needing both sorted maintenance and frequent inserts/deletes. With a tree, lookup and update by key are O(log n) worst-case in a comparison model.

Hash tables do not directly provide key order, so every range query may require scanning the entire table or adding another index.

### 10.4. Graph Storing Vertex Labels and Neighbor Sets

In a graph representation, a **map ID → vertex object** enables looking up vertices by ID. Each vertex can store a **set of neighbor IDs** for fast edge-existence checks:

```python
vertices = {
    "A": {"B", "C"},
    "B": {"A"},
    "C": {"A"},
}

assert "C" in vertices["A"]  # There is an edge from A to C.
```

If neighbors must be iterated in ascending order, a hash set does not guarantee that order; use a sorted array or ordered tree structure depending on update frequency. For dense graphs, an adjacency matrix is also worth considering; choosing the **neighbor set's** structure partly determines the complexity of the entire algorithm.

### 10.5. Do Stack, Queue, and Heap Replace Set/Map?

- **Stack** supports LIFO, good for depth-first traversal or undo, without O(1) key lookup via `push/pop` alone.
- **Queue/deque** supports FIFO or double-ended operations, good for job pipelines and BFS, without maintaining key → value mappings.
- **Heap** supports extracting the highest-priority element, yet looking up an arbitrary key is usually not fast without a secondary index.

They can be combined: e.g., a **queue** holding pending jobs, a **map** mapping ID → job status, and a **set** recording processed IDs. When combining multiple structures, maintain invariants across them and account for **secondary index** update costs.

## 11. Choosing Based on Workload

A sound decision process:

1. **Specify exact operations:** membership, `get`, `put`, `remove`, iteration by key, range queries, min/max, or index access?
2. **Specify keys:** equality only, stable hashing, or consistent total ordering?
3. **Measure frequencies:** what percentage of operations are reads vs. updates? Batch updates or one-by-one?
4. **Choose invariants:** forbid duplicate keys, preserve key order, preserve insertion order, or maintain secondary indexes?
5. **Compute sequence-level costs:** do not inspect just one call; for sorted arrays, repeated middle insertions can be O(n²); for hash tables, factor in rehashing; for unbalanced BSTs, consider sorted inputs.
6. **Consider memory:** array spare capacity, empty buckets/tombstones, node pointers, balance metadata, and peak memory during rebuilds.
7. **Verify with real workloads:** for tiny sets, overhead dominates; for large sets, Big-O and locality decide.

### 11.1. Quick Decision Table

| Goal | Option to try first | Reason |
|---|---|---|
| Very small set/map, simple code, no hash/order needed | Unsorted array | Minimal auxiliary structure, easy linear scan. |
| Nearly static data, need key lookup and sorted output | Sorted array | O(log n) binary search, O(n) key traversal, good locality. |
| Frequently modifying nodes at already-held pointers | Linked list | O(1) relinking once node is known; key search remains O(n). |
| Exact key lookups and heavy updates | Hash set/map | O(1) expected with good hashing/load. |
| Key ranges, order, min/max, and frequent updates | Balanced search tree | O(log n) search/insert/delete; ordered iteration. |
| Need only highest-priority element | Heap | Priority interface, not equivalent to an ordered map. |

## 12. Common Implementation Mistakes

1. **Forgetting to check duplicates in a set or map.** Calling `append` on an array or prepending a node in a linked list without checking existing keys breaks `size` and uniqueness semantics.
2. **Confusing `get` with checking value != `None`.** A map can store `None` as a valid value. If `get` returns `None` on missing keys, use an explicit API or sentinel to distinguish them.
3. **Confusing "sorted array" with "fixed-size array".** Key ordering and resizable capacity are two orthogonal axes.
4. **Calling unsorted-array `put` O(1) just because `append` is O(1).** You must check whether the key already exists first.
5. **Using binary search on an unsorted array.** The algorithm depends on the ordering invariant; without it, results are unreliable.
6. **Claiming linked-list delete by key is O(1).** Relinking once you have the node may be O(1), yet finding the node/predecessor can take O(n).
7. **Comparing `hash(a) == hash(b)` and treating a and b as equal.** Collisions allow distinct keys to share a hash; you must check the equality relation.
8. **Mutating a key object while it is inside a hash table/BST.** Can change its logical lookup placement without updating the actual representation.
9. **Failing to rehash when buckets overload.** Keeping `m` fixed as `n` grows lengthens buckets, degrading `get` toward linear search.
10. **Deleting open-addressing slots improperly.** Setting a slot straight to EMPTY can sever probe paths to keys further down; use tombstones or a valid deletion algorithm.
11. **Calling an arbitrary BST O(log n) worst-case.** Self-balancing or an equivalent shape guarantee is required.
12. **Mixing up iteration order and key order.** Python `dict` preserves insertion order, not sorted key order; hash sets generally do not guarantee iteration order.
13. **Ignoring auxiliary memory and rebuild costs.** Buckets, nodes, metadata, and rehashing/rebalancing all affect real performance.
14. **Using Python `list` as a linked list.** Python `list` is a dynamic array of references; `pop(0)` can take O(n), not O(1) linked-list `head` removal.
15. **Evaluating an entire system using only one structure.** A record appearing across a map, queue, and heap requires coordinated updates/sync to avoid breaking invariants.

## 13. Self-Check

**Question 1.** Why can a set stored in an unsorted array not claim general `add(x)` is O(1) even though `append(x)` is O(1) amortized?

**Answer:** It must check whether `x` is already present to avoid duplicates. Without an index, searching takes O(n); only the final write is O(1) amortized.

**Question 2.** A sorted-array map has `n` pairs. Why is `get(k)` O(log n) while `put(k,v)` for a new key can be O(n)?

**Answer:** Binary search finds the index in O(log n), yet inserting in order requires shifting subsequent pairs, taking O(n) worst-case.

**Question 3.** A linked map holds a pointer to node `before`. How long does deleting the node after it take? What if only the key to delete is known?

**Answer:** Given a valid `before` pointer, relinking takes O(1). Given only the key, scanning to find the node usually takes O(n) total.

**Question 4.** If two different keys share the same hash value, is a hash map allowed to treat them as one key?

**Answer:** No. A collision means only the same hash slot; keys must be compared by equality. Only equal keys are handled as the same key.

**Question 5.** Why must expanding a hash table redistribute keys into new buckets?

**Answer:** Bucket index depends on bucket count `m`. When `m` changes, `hash(key) mod m` may change, so pairs must move to their new table locations.

**Question 6.** A hash table has `n` elements and `m` buckets. What is the load factor `α`?

**Answer:** `α = n/m`. With chaining under a good distribution assumption, the expected number of elements per bucket relates to `α`; load must be controlled to keep expected operations fast.

**Question 7.** A plain BST inserts keys `1, 2, 3, 4, 5` in ascending order. Is looking up key 5 guaranteed to be O(log n)?

**Answer:** No. An unbalanced BST can degenerate into a right-skewed chain of height Θ(n), making lookup O(n). Only self-balancing trees guarantee O(log n) height.

**Question 8.** When needing all keys in range `[100,200]` repeatedly, should you consider a hash map or an ordered balanced tree?

**Answer:** A balanced tree is advantageous for frequent range queries: it reaches the boundary in O(log n) and iterates `k` results in O(k). Hash maps do not keep keys sorted, usually forcing scans over many buckets/elements.

**Question 9.** If a map stores `{"A": None}`, does `get("A")` returning `None` prove key `"A"` does not exist?

**Answer:** No. `None` can be a valid value. Use `contains_key`, a presence check, or an API throwing/returning a dedicated sentinel on missing keys.

**Question 10.** How can a set be implemented using a map?

**Answer:** Use each set element as a map key with a shared marker value. `add` maps to `put`, `contains` to `contains_key`, and `remove` to deleting the key.

**Question 11.** Why is a hash map O(1) expected yet still O(n) in the worst case?

**Answer:** If many keys fall into the same bucket or probe chain, an operation may examine up to `n` elements. The expected bound rests on hash/load distribution assumptions, not an absolute guarantee across all inputs.

**Question 12.** You need to store adjacent vertices in a graph and frequently ask "is there an edge to `u`?", with no ordered iteration needed. Which type should you choose?

**Answer:** A hash set is typically suitable for expected O(1) membership. If neighbors must be exported in order, sort on output or use an ordered structure.

## Takeaways

- **Sets and maps are ADTs:** sets store unique elements; maps store unique-key → value pairs. They can use **arrays, linked lists, hash tables, or trees** behind a similar interface.
- **Unsorted arrays and linked lists:** O(n) key lookup; writing/relinking can be O(1) when position is already known and absence is guaranteed, yet general `put` still has to search.
- **Sorted arrays:** O(log n) lookup, efficient ordered key iteration; mid-array insert/delete is usually O(n) due to shifting.
- **Hash tables:** O(1) expected lookup/insert/delete when hashing and load factor are good; subject to collisions, rehashing, and O(n) worst case; no inherent key ordering guarantee.
- **Self-balancing search trees:** O(log n) worst-case lookup/insert/delete, supporting ordering and range queries; unbalanced BSTs can degrade to O(n).
- Choose structures by **which operations must be fast, key comparison/hashing semantics, invariants, update volume, output order, and memory**, not merely by name or a single Big-O figure.
