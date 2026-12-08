# Why Standard Hash Tables Do Not Efficiently Support Order Queries

A **hash table** excels at answering **"Does key `K` exist, and what is its value?"**. Yet when asked **"What is the smallest key?", "Which key comes right after `K`?", or "Which keys lie between 100 and 200?"**, a standard hash table loses the edge it had on exact lookups.

For example, a learning system stores `studentId → score`. Querying `studentId = 1024` is an **exact-key lookup**; querying **all IDs in `[1000, 2000]` in ascending order** is an **order query**. Both can be answered using a hash table, yet their costs differ dramatically.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, focusing on **invariants, operations, and time/memory complexity** when choosing among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. The goal is to understand **why hash-based placement does not preserve key order**, distinguish types of "order", analyze slow queries yourself, and pick suitable replacement structures or secondary indices.

## 1. Classifying queries before picking a structure

Assume a map stores `key → value` pairs with comparable keys, such as integers, timestamps, or strings under a deterministic comparison rule.

| Query category | Example | What does it require? |
| --- | --- | --- |
| **Exact match** | `get(120)`, `contains(120)` | Whether exact key `120` is present |
| **Min/max** | Smallest/largest key | Order comparison across keys |
| **Predecessor** | Largest key strictly `< 120` | `<` relation among keys |
| **Successor** | Smallest key strictly `> 120` | `>` relation among keys |
| **Lower bound** | First key `>= 120` | Locating the start of a range |
| **Range query** | All keys `100 <= k <= 200` | Filtering by order and potentially returning in order |
| **Sorted iteration** | Visit keys smallest to largest | Maintaining or building global order |
| **Rank** | How many keys are `< 120`? | Counting preceding keys |
| **Select** | What is the `i`-th smallest key? | Positional index after sorting |

**Standard hash maps optimize mainly for the first group: locating keys via equality**, rather than serving as an index capable of navigating `<`, `>`, or ranges.

Do not confuse **"highest score"** with **"largest key"**. If the map is `studentId → score`, then `max(key)` picks the largest ID, not the top score. Ordering by **score values** requires an index keyed by `score` or scanning all key–value pairs.

## 2. How hash-table placement loses key order

A hash table with `m` buckets may determine storage position via:

\[
\operatorname{bucket}(k)=h(k)\bmod m.
\]

Hash function `h` is designed to **scatter keys** across locations so buckets stay small in typical cases. It carries **no contract** that smaller keys land in smaller buckets, or that adjacent buckets hold adjacent keys.

Example with `h(k)=k`, `m=7`:

| Key | Bucket `k % 7` |
| ---: | ---: |
| 10 | 3 |
| 20 | 6 |
| 30 | 2 |
| 40 | 5 |
| 50 | 1 |

Sorting keys ascending gives: `10, 20, 30, 40, 50`. Traversing by **bucket index** gives: `50, 30, 10, 40, 20`.

```text
Bucket array (m=7):

bucket[0] :  —
bucket[1] :  50
bucket[2] :  30
bucket[3] :  10
bucket[4] :  —
bucket[5] :  40
bucket[6] :  20

Physical bucket order ≠ numeric key order.
```

This is even a simple illustrative hash function, without bit mixing, random seeds, or multiple colliding keys per bucket. In real hash maps, inferring key order from bucket slots is even less of a valid assumption.

### 2.1. Collisions put multiple keys in a bucket without creating order

Suppose `m=5`, and keys `7, 12, 17` all go to bucket `2`. With linked-list **separate chaining**, that bucket might hold:

```text
bucket[2] → [17] → [12] → [7] → null
```

or another order depending on insertion sequence. **Linked lists in buckets are not sorted by key** unless an implementation explicitly maintains sorting. Even if **each bucket individually** were kept sorted, the whole table still lacks global order because bucket positions themselves do not follow key order.

With **open addressing**, entries can also be shifted to other slots by probing rules, so physical slot order has even less relation to key order.

### 2.2. Hashing uses equality; ordering needs comparison

To look up exact key `q`, a hash table typically:

1. Computes `h(q)` to find the corresponding bucket/probe path.
2. Compares encountered keys with `q` via **equality**.
3. Returns the result if a key equals `q`.

To find the smallest key `>= q`, we need to know **which keys are greater than or equal to `q` and which among them is smallest**. That requires an **order relation**, not just equality.

A valid hash contract requires:

\[
a=b \Longrightarrow h(a)=h(b),
\]

yet **does not** require:

\[
a<b \Longrightarrow h(a)<h(b).
\]

Even if hashes happen to increase across one range of keys, modulo compression into `m` buckets and collision handling can break monotonicity. **General hash tables do not preserve order**, so never rely on an accidental property of one hash function to answer order queries.

## 3. Two very different invariants: hash map vs. search tree

To see why one structure supports order queries efficiently, compare **invariants**.

### 3.1. Invariants of a hash table

A valid hash map generally guarantees:

- Each logical key appears at most once.
- Keys equal under equality have compatible hashes.
- Entries sit where lookup from the key's hash reaches them.
- Entry count and bucket links/probe paths are managed accurately.

**There is no invariant saying "every key on the left is smaller than every key on the right".**

### 3.2. Invariants of a binary search tree

A key-ordered **binary search tree (BST)** maintains the condition:

```text
                [30]
               /    \
            [15]    [45]
            /  \    /  \
          [10] [20][40] [50]
```

For every node with key `k`, **all keys in the left subtree are less than `k`**, and **all keys in the right subtree are greater than `k`** (assuming distinct keys). Thanks to this condition:

- Finding `>= 23`: if node `30` qualifies, better candidates can lie in its left branch; if node `15` does not qualify, its entire left subtree can be skipped.
- *In-order* traversal (left–node–right) yields keys in ascending order.
- Range queries can skip **entire branches** outside the range.

An **unbalanced** BST can degenerate into a chain of length `n`, making operations `O(n)`. Structures like **AVL trees** or **red-black trees** maintain balance so height stays `O(log n)`; only then do standard logarithmic guarantees hold.

### 3.3. Why can a hash table not "skip an entire branch"?

In a BST, if `k < low`, keys in `k`'s left subtree are also less than `low`: the entire subtree can be **pruned**.

In a hash table, one bucket holding key `10` says nothing about the next bucket: it might hold `10000`, `3`, or be empty. Nothing lets you discard an entire range of buckets based on `low` and `high`. To avoid missing matches, an algorithm using only a hash map usually must **inspect every key**.

## 4. Distinguishing three meanings of "order"

Saying "ordered map" can mislead unless you clarify **ordered by what**.

| Order type | Rule | Helps find minimum key quickly? |
| --- | --- | --- |
| **Sorted / key order** | Compares keys via `<`, `>`, or comparator | Yes, if the structure maintains the corresponding index |
| **Insertion order** | Keys visited in the order first added | **No**; the first inserted key need not be smallest |
| **Access order** | Recently accessed entries move per policy, e.g., LRU | **No**; reflects usage history |

Example:

```text
Insert in order: 40, 10, 30, 20
Insertion order: 40, 10, 30, 20
Key-sorted order: 10, 20, 30, 40
```

A map preserving **insertion order** is great for displaying items as added or tracking history, yet does not natively speed up **min/max, predecessor, successor, or key ranges**.

### 4.1. Examples in real APIs

- **Python `dict`:** since Python 3.7, insertion order is part of the language spec. Even so, `for k in d` **does not** iterate keys in numeric or lexicographical order, unless you inserted them in that order and never altered insertion history.
- **Java `LinkedHashMap`:** can preserve insertion order or access order by configuration; **Java `TreeMap`** is what provides key-sorted order via a comparator.
- **C++ `std::unordered_map`:** promises no key-sorted iteration order; **`std::map`** iterates by the key comparator.
- **Go `map`:** specifies no deterministic iteration order. Never rely on one run's iteration to infer sorted order.

**Important distinction:** documentation may say "a hash map library has guaranteed iteration order", yet that can still mean **insertion order**, **not key-comparison order**. Libraries combining an extra sorted index are a hybrid model, no longer just a pure hash table.

## 5. Min/max queries on a hash map

Given a map with `n` keys and no maintained order metadata, finding the **smallest key** requires scanning current keys:

```python
scores = {40: 8, 10: None, 30: 0, 20: 9}

minimum_id = min(scores)         # 10
maximum_id = max(scores)         # 40

assert minimum_id == 10
assert maximum_id == 40
```

Both `min(scores)` and `max(scores)` scan the dict's keys, usually needing **`O(n)` comparisons**; values like `None` or `0` do not change **key** order.

Pseudocode representation:

```text
find_min_key(map):
    if map is empty:
        report EMPTY or return None in Option type

    candidate = first key when iterating
    for each remaining key k:
        if k < candidate:
            candidate = k
    return candidate
```

Never take "the first key yielded by iteration" as **min** if the map only maintains insertion order or internal bucket order. If the map is empty, `min` has no result; in Python `min({})` raises `ValueError` unless `default` is supplied.

### 5.1. Why must worst-case examine every key?

Suppose an algorithm has skipped inspecting some key `u`. Because a hash table imposes no key-order constraint on `u` from already-visited buckets, `u` **could be smaller than every key seen so far**. If the algorithm stops early without checking, it cannot guarantee the right answer on all inputs.

Therefore, on a **hash map without extra order metadata**, finding min/max via scanning has an **`\Omega(n)` lower bound in the general comparison model**, and scanning achieves `O(n)`.

One could maintain a `current_min` variable for **`O(1)` min reads**, yet that invariant must be kept across every operation—especially when **deleting the minimum key itself**, which can force an `O(n)` rescan or an ordered index. Speeding up one read does not keep every operation `O(1)`.

## 6. Predecessor, successor, and lower_bound

For key set `K = {10, 20, 30, 40, 60}`:

- **Strict predecessor of 30:** largest key **`< 30`**, i.e., `20`.
- **Strict successor of 30:** smallest key **`> 30`**, i.e., `40`.
- **Lower bound of 35:** smallest key **`>= 35`**, i.e., `40`.
- **Upper bound of 30:** smallest key **`> 30`**, i.e., `40`.

Subtle detail: `lower_bound(30) = 30`, whereas `successor(30) = 40`. The two differ when the query key already exists.

### 6.1. Approach on a hash map: full scan

```python
def predecessor(keys_map: dict, q: int):
    candidate = None  # In this example, all keys are int
    for k in keys_map:
        if k < q and (candidate is None or k > candidate):
            candidate = k
    return candidate


def lower_bound(keys_map: dict, q: int):
    candidate = None
    for k in keys_map:
        if k >= q and (candidate is None or k < candidate):
            candidate = k
    return candidate


data = {40: "d", 10: "a", 60: "e", 20: "b", 30: "c"}

assert predecessor(data, 30) == 20
assert predecessor(data, 10) is None
assert lower_bound(data, 35) == 40
assert lower_bound(data, 30) == 30
assert lower_bound(data, 61) is None
```

Each query costs **`O(n)` time and `O(1)` auxiliary space** storing one candidate. Here `None` signals **no qualifying key** because keys are restricted to `int`; if `None` were a valid key, a sentinel or explicit presence type would be required.

No single-bucket check can directly reveal the key just before or after `q`: `hash(q)` only locates **keys equal to `q`**, telling nothing about ordered neighbors.

### 6.2. Approach on a sorted key sequence

```python
from bisect import bisect_left, bisect_right

sorted_keys = [10, 20, 30, 40, 60]

def predecessor_sorted(keys, q):
    pos = bisect_left(keys, q)
    return keys[pos - 1] if pos > 0 else None

def lower_bound_sorted(keys, q):
    pos = bisect_left(keys, q)
    return keys[pos] if pos < len(keys) else None

def successor_sorted(keys, q):
    pos = bisect_right(keys, q)
    return keys[pos] if pos < len(keys) else None

assert predecessor_sorted(sorted_keys, 30) == 20
assert lower_bound_sorted(sorted_keys, 30) == 30
assert successor_sorted(sorted_keys, 30) == 40
```

Thanks to the **sorted-keys invariant**, binary search locates the position in **`O(log n)`** comparisons. However, using an **array/list** as the sorted sequence means inserting or deleting in the middle can shift **`O(n)` elements**. We trade update cost for order-query speed.

## 7. Range query: finding all keys in an interval

Suppose we need keys `low <= k <= high`:

```python
prices = {
    35: "sp-35",
    10: "sp-10",
    50: "sp-50",
    20: "sp-20",
    40: "sp-40",
}

low, high = 20, 40

# On a hash map: must inspect all keys.
matching = [(k, v) for k, v in prices.items() if low <= k <= high]
assert {k for k, _ in matching} == {20, 35, 40}

# If the API requires ascending keys, results must also be sorted.
matching.sort(key=lambda item: item[0])
assert matching == [
    (20, "sp-20"), (35, "sp-35"), (40, "sp-40")
]
```

Let `n` be total entries and `k` be matching entries in range:

1. **Filtering** by scanning the hash map: `O(n)` time and `O(k)` memory to hold results.
2. If **sorted output** is required, sorting `k` matches adds `O(k log k)` comparisons (extra space depending on sort algorithm).
3. Total time is **`O(n + k log k)`** under constant-cost key comparisons.

When the range has **zero matches** (`k=0`), a hash map still normally scans **`n` keys** to prove nothing lies in the range. That contrasts sharply with an ordered tree, which jumps to the start bound in `O(log n)` and sees the empty range without scanning all keys.

### 7.1. Range query on a sorted key array

```python
from bisect import bisect_left, bisect_right

data = {35: "sp-35", 10: "sp-10", 50: "sp-50",
        20: "sp-20", 40: "sp-40"}
ordered_keys = sorted(data)

left = bisect_left(ordered_keys, 20)
right = bisect_right(ordered_keys, 40)

result = [(key, data[key]) for key in ordered_keys[left:right]]
assert result == [
    (20, "sp-20"), (35, "sp-35"), (40, "sp-40")
]
```

**Once `ordered_keys` is built**, finding both bounds takes `O(log n)`, and collecting `k` results takes `O(k)`; totaling **`O(log n+k)`** per query (excluding slice-copying cost if iterating). Yet building `ordered_keys = sorted(data)` upfront costs **`O(n log n)`** time and **`O(n)`** extra space.

Re-sorting from scratch on every query forfeits this advantage. To make frequent range queries fast, **maintain the ordered index across updates**.

## 8. Sorted iteration, rank, select, and top-k queries

These queries all need more structure than equality lookups.

### 8.1. Iterating all keys in ascending order

```python
mapping = {30: "c", 10: "a", 20: "b"}
for key in sorted(mapping):
    print(key, mapping[key])
# 10 a
# 20 b
# 30 c
```

A hash map extracts `n` keys in **`O(n)`** traversal time, yet **sorting keys** with a general comparison sort adds **`O(n log n)`**. If the structure is already a **balanced search tree**, an *in-order* traversal emits all `n` entries in ascending key order in **`O(n)`** once the tree is built.

### 8.2. Rank and select

For sorted keys `[10, 20, 30, 40, 60]`:

- `rank(30) = 2` counting keys **strictly less than 30** under 0-based indexing.
- `select(2) = 30` picking the **3rd smallest key** at 0-based index `2`.

On a standard hash map:

- `rank(q)`: must count how many keys `< q`, typically **`O(n)`**.
- `select(i)`: can build a sorted list and index `i` in **`O(n log n)`** simply; a selection algorithm can achieve **`O(n)` expected** on extracted keys, yet still is not **`O(log n)`** direct indexing via hash.

A **standard balanced BST** does not automatically support `rank/select` in `O(log n)`: to get that, augment each node with **subtree-size** metadata and maintain it across rotations, inserts, and deletes (*order-statistic tree*). This is a clear example of how an **auxiliary invariant** unlocks new query capabilities.

### 8.3. Top-k, priority, and confusion with heaps

To find the **`k` largest values** by a score field, scanning `n` entries while maintaining a **min-heap of size `k`** takes **`O(n log k)`** time and `O(k)` auxiliary space for `1 <= k <= n`. That can beat sorting all `n` entries in `O(n log n)` when `k` is small.

**Heaps** shine when an application needs to peek/pop the highest-priority element: peeking the top is usually `O(1)`, pushing/popping is `O(log n)`. Yet a heap **does not efficiently support arbitrary range queries and key predecessors**; the heap array enforces only **parent–child** priority invariants, not full sorting.

If you need both **lookup by ID** and **popping the task with earliest deadline**, consider **hash map + priority queue/heap**, alongside a policy syncing both structures and handling deletion or priority updates.

## 9. Complexity comparison table by goal

Let `n` be key count and `k` be result count in a range query. Assume key hashing/equality and key comparisons cost `O(1)`; for hash maps, `O(1)` denotes **expected/average under reasonable hash distribution**, not an absolute worst-case bound.

| Operation | Standard hash map | Key-balanced search tree | Sorted key array |
| --- | --- | --- | --- |
| Exact `get(key)` | Expected `O(1)` | `O(log n)` | `O(log n)` to locate |
| Insert new key | Expected `O(1)` amortized | `O(log n)` | `O(n)` due to shifting |
| Delete key | Expected `O(1)` | `O(log n)` | `O(n)` due to shifting |
| Min/max by key | `O(n)` if scanning | `O(log n)` to boundary; `O(1)` if valid boundary pointers kept | `O(1)` |
| Predecessor/successor | `O(n)` if scanning | `O(log n)` | `O(log n)` |
| Lower/upper bound | `O(n)` if scanning | `O(log n)` | `O(log n)` |
| Key range | `O(n+k log k)` if sorted output needed | `O(log n+k)` | `O(log n+k)` |
| Export all keys sorted | `O(n log n)` | `O(n)` | `O(n)` |
| Rank/select | Usually `O(n)`+ without index | `O(log n)` **if** augmented with subtree-size | Rank `O(log n)`, select `O(1)` |
| Structure memory | `O(n)` with controlled load factor | `O(n)` | `O(n)` |

**Table caveats:** this models **maps keyed by comparable keys**, not hash maps paired with a sorted index. For range queries, emitting `k` results cannot take less than `\Omega(k)` just for output. For sorted arrays, random access and maintaining sorted invariants are assumed. For balanced trees, `O(log n+k)` assumes range traversal advances in-order to successive elements without restarting from the root for each element.

### 9.1. When `n` is tiny, Big-O isn't everything

For a few dozen elements, scanning an array or hash map linearly can beat tree operations due to **cache locality**, node allocation costs, and implementation constants. Choose based on **query/update frequency, dataset size, latency requirements, and memory**, not just one Big-O cell.

## 10. Why adding "insertion order" to a hash map isn't enough

Some maps thread a linked list across entries in insertion order:

```text
Hash index:      key ─► concrete entry
Insertion list:  40 ⇄ 10 ⇄ 30 ⇄ 20
```

This structure can:

- Look up exact keys fast via hashing.
- Iterate in insertion order fast, once per entry.
- Unlink an entry from the insertion list once a reference to it is found.

Yet **`40 ⇄ 10 ⇄ 30 ⇄ 20` is not sorted by key**. Finding min, predecessor, or key ranges still requires scanning or adding a **sorted index**.

Similarly, some hash tables use **trees inside buckets** to defend against long collision chains. Those trees organize only **keys sharing that bucket**; they do not sort all buckets globally in one search tree. Unless an API promises otherwise, **treeified buckets do not create a sorted map**.

## 11. Which alternatives fit when ordering is needed?

| Primary requirement | Structure to consider | Reason |
| --- | --- | --- |
| Frequent exact-key lookup | **Hash map** | Expected constant-time lookup |
| Key-ordered lookup and iteration | **Balanced BST / ordered map** | Navigates by comparator, `O(log n)` |
| Heavy range queries on large stored data | **B-tree / B+ tree index** | Keys ordered across pages/nodes, favorable for range scans |
| Relatively static data, many `lower_bound` queries | **Sorted key array + binary search** | `O(log n)` queries, good memory sequentiality |
| Only highest-priority job needed | **Heap / priority queue** | Fast top peek/pop, no full order needed |
| Need exact ID lookup plus range by score | **Hash map + ordered secondary index** | Two independent access paths, trading updates and memory |
| Need insertion order or LRU | **Insertion/access-ordered map** | Order reflects history, **not** ascending keys |

### 11.1. Ordered maps backed by balanced trees

An **ordered map** stores key–value pairs in a balanced search tree under a defined comparator. Supporting libraries expose operations such as `lower_bound`, `upper_bound`, `firstKey`, `lastKey`, and `subMap`.

Trade-offs:

- `get/put/remove` typically cost **`O(log n)`**, rather than a hash map's expected `O(1)`.
- Range queries avoid scanning all `n` entries.
- Each tree node carries pointers and balance metadata; requires a stable, consistent comparator satisfying **total order** or strict weak ordering per API.

Common library examples: **Java `TreeMap`**, **C++ `std::map`**. In Python, **built-in `dict` is not a key-sorted ordered map**; you can use a sorted list with `bisect` from the standard library, or a suitable ordered-index library when permitted.

### 11.2. B-trees and B+ trees for large range scans

For disk-backed or paged-memory data, multi-way trees such as **B-trees/B+ trees** pack many keys per node/page, reducing page accesses compared to a plain binary BST. B+ trees are especially favorable for **range scans** because keys/records sit in order inside leaves and leaves can be linked.

In an I/O model with block size `B`, a good range scan can take roughly **`O(log_B n + k/B)` block reads**, assuming suitable key/leaf layout and storage properties. That is an I/O estimate, **not** a CPU-time formula applying automatically to every database. Moreover, range queries on unindexed columns may still scan the entire table.

### 11.3. Sorted arrays and invariants

If keys rarely change, storing a sorted key array is very clean:

```text
keys = [10, 20, 30, 40, 60]
       ↑
    always maintain keys[i] < keys[i+1]
```

Searching with `bisect` is `O(log n)`, and range scans take `O(log n+k)`. Yet **mid-array insertion** shifts elements, costing `O(n)`. Continually updated key sets should consider an ordered tree instead of a plain sorted list.

## 12. Combining a hash map and an ordered index

Many systems need **both** query types:

1. `get(id)`: fetch a profile by ID.
2. `list_by_score(low, high)`: list profiles whose score falls in an interval, sorted by ascending score.

One organization is:

```text
               ┌────────────────────────┐
id ───────────►│ Hash map id → record   │  (exact lookup)
               └────────────────────────┘
                            ▲
                            │ use id to fetch record
               ┌────────────────────────┐
score range ──►│ Ordered index (score,id)│ (range/sorted scan)
               └────────────────────────┘
```

The ordered index should store `(score, id)` rather than just `score` if multiple profiles can tie on score. That forms a **distinct index key**, preventing tied entries from colliding or overwriting one another. The comparator must be stable and specify how `None`/unscored records are handled.

### 12.1. Invariants of two parallel structures

- Every `id` in the ordered index has a corresponding record in the hash map.
- Every index-eligible record appears **exactly once** under its corresponding order key.
- When a score changes, you must **delete the old index entry** and **insert the new index entry**; never update only the hash-map record.
- When deleting a profile, delete from the index too.
- When multiple actors can update concurrently, both updates must run **consistently/atomically** as required, e.g., via transactions.

A hash map does not magically gain fast range queries just by holding a pointer to an ordered index. **The ordered index itself** supplies that capability, at the price of typically **`O(n)` extra space** and `O(log n)` update maintenance if backed by a balanced tree.

## 13. Python example: hash map combined with a sorted key list

To highlight trade-offs, let us implement an **academic model** accepting only **`int` keys**:

- `_values`: Python `dict`, serving exact lookups.
- `_keys`: Python `list` keeping keys ascending, serving order queries.

**Note:** this uses a **sorted array** secondary index, not a balanced tree. Hence inserting/deleting new keys can take **`O(n)`**, even though `get`, `lower_bound`, and `range` are clean. The goal is exposing invariants and trade-offs without building an AVL/red-black tree from scratch.

```python
from bisect import bisect_left, bisect_right


class IndexedMap:
    def __init__(self):
        self._values = {}
        self._keys = []

    @staticmethod
    def _require_int(key):
        if type(key) is not int:
            raise TypeError("Example accepts only int keys")

    def __len__(self):
        return len(self._values)

    def lookup(self, key):
        self._require_int(key)
        if key in self._values:
            return (True, self._values[key])
        return (False, None)

    def put(self, key, value):
        self._require_int(key)
        if key in self._values:
            self._values[key] = value
            return False  # Update, no new key added

        pos = bisect_left(self._keys, key)
        self._keys.insert(pos, key)
        self._values[key] = value
        return True       # Added a new key

    def delete(self, key):
        self._require_int(key)
        if key not in self._values:
            return (False, None)

        value = self._values[key]
        pos = bisect_left(self._keys, key)
        assert pos < len(self._keys) and self._keys[pos] == key
        self._keys.pop(pos)
        del self._values[key]
        return (True, value)

    def min_key(self):
        return self._keys[0] if self._keys else None

    def max_key(self):
        return self._keys[-1] if self._keys else None

    def lower_bound(self, query):
        self._require_int(query)
        pos = bisect_left(self._keys, query)
        return self._keys[pos] if pos < len(self._keys) else None

    def predecessor(self, query):
        self._require_int(query)
        pos = bisect_left(self._keys, query)
        return self._keys[pos - 1] if pos > 0 else None

    def successor(self, query):
        self._require_int(query)
        pos = bisect_right(self._keys, query)
        return self._keys[pos] if pos < len(self._keys) else None

    def rank(self, query):
        self._require_int(query)
        return bisect_left(self._keys, query)

    def select(self, index):
        if type(index) is not int:
            raise TypeError("index must be int")
        if index < 0 or index >= len(self._keys):
            raise IndexError("index outside key set")
        return self._keys[index]

    def range_items(self, low, high):
        self._require_int(low)
        self._require_int(high)
        if low > high:
            return []
        start = bisect_left(self._keys, low)
        stop = bisect_right(self._keys, high)
        return [(k, self._values[k]) for k in self._keys[start:stop]]

    def validate(self):
        assert len(self._keys) == len(self._values)
        assert all(
            self._keys[i - 1] < self._keys[i]
            for i in range(1, len(self._keys))
        )
        assert set(self._keys) == set(self._values)
        return True
```

### 13.1. Exercising exact lookups, updates, deletions, and order queries

```python
index = IndexedMap()

assert index.put(40, "D")
assert index.put(10, None)  # None is a valid value
assert index.put(30, 0)     # 0 is a valid value
assert index.put(20, "B")
assert index.validate()

assert index.lookup(10) == (True, None)
assert index.lookup(99) == (False, None)
assert index.min_key() == 10
assert index.max_key() == 40
assert index.lower_bound(25) == 30
assert index.predecessor(30) == 20
assert index.successor(30) == 40
assert index.rank(30) == 2
assert index.select(2) == 30
assert index.range_items(15, 35) == [(20, "B"), (30, 0)]

assert not index.put(30, 99)   # Value change only
assert index.lookup(30) == (True, 99)
assert len(index) == 4

assert index.delete(10) == (True, None)
assert index.delete(10) == (False, None)
assert index.min_key() == 20
assert index.validate()
```

In this implementation, `min_key()` and `max_key()` return `None` when empty; that is unambiguous because keys are restricted to `int`, excluding `None`. `lookup()` and `delete()` return a `found` flag so **missing keys are never confused with valid `None` values**.

### 13.2. Complexity of the model

| Method | Time |
| --- | --- |
| `lookup` | Expected `O(1)` from hash map |
| `put` updating old key | Expected `O(1)` |
| `put` new key | `O(log n)` to locate + **`O(n)` element shift** = `O(n)` |
| `delete` present key | `O(log n)` to locate + **`O(n)` element shift** = `O(n)` |
| `min_key`, `max_key`, `select(i)` | `O(1)` |
| `lower_bound`, `predecessor`, `successor`, `rank` | `O(log n)` |
| `range_items` with `k` results | `O(log n+k)` |
| `validate` | `O(n)` expected to compare sets, never called on hot path |
| Space | **`O(n)`** for dict + key list |

**Exception and concurrency limitations:** this is an educational model for sequential execution, offering no *failure atomicity* if memory allocation fails between updating the two structures. In real applications, use recovery/transactions, locks, or an index structure designed for atomic updates. Do not treat the example as a production-ready ordered map.

### 13.3. When to replace the list with a balanced tree?

If `n` is large with **frequent inserts/deletes**, `_keys`'s `O(n)` shift cost becomes a bottleneck. Replacing `_keys` with an **ordered tree** drops index updates to `O(log n)` while keeping `lower_bound` and range scans at `O(log n+k)`. If logarithmic `rank/select` is needed, the tree needs subtree-size metadata as noted earlier.

## 14. Cases needing ordering by value instead of key

In practice, "order" often does not mean ID order:

```text
id → score
101 → 80
102 → 95
103 → 80
```

An index sorted by ID helps find the smallest `id`, **not** students scoring `80..90` quickly. To query by score, the index should look like:

```text
(score, id) → reference to record

(80,101)
(80,103)
(95,102)
```

Including `id` in the index key distinguishes records with **tied scores**. Range queries on score can then use composite-key bounds or a fitting comparator.

Systems supporting queries across multiple columns (score, timestamp, name, status) may need **multiple indices**, each organized in its own order. The price paid is **memory and update cost**; you cannot optimize every query without trade-offs.

### 14.1. `None`, NaN, and comparators

If a score can be ungraded (`None`) or contain `NaN`, define indexing rules explicitly:

- Exclude ungraded records from the score index, or place them in a dedicated group by policy.
- Do not apply direct numeric comparisons between `None` and integers/floats in Python.
- For floats, `NaN` violates standard ordering comparisons; before using an ordered index, define an explicit **canonicalization or total-order** policy.

**Comparator invariants** matter just as much as hash/equality invariants: ordering must be stable, consistent, and never mutate silently after an element enters the index.

## 15. Another scenario: priorities, deadlines, and "upcoming" queries

Suppose a task manager needs:

- Find a task by ID: `get(taskId)`.
- Get the task with the **earliest deadline**: `min(deadline)`.
- List tasks with deadlines from today through week's end: **range by deadline**.

A `taskId → task` hash map optimizes only ID lookups. A **heap by deadline** fits when mainly fetching the earliest deadline; an **ordered map/tree by `(deadline, taskId)`** fits better when **listing an entire deadline range** and deleting/editing in order.

When combining structures, maintain update invariants:

```text
Add task      → add to hash map and deadline index
Edit deadline → delete old deadline key, insert new key
Delete task   → remove from both indices
```

Updating a deadline in the record without updating the secondary index causes min/range queries to return **stale results even while `get(taskId)` stays right**. That is an **inter-structure inconsistency bug**.

## 16. Amortized complexity and myths about "fast hash tables"

One sometimes hears: "Hash tables are `O(1)` and trees are `O(log n)`, so hash tables are always faster." That reasoning misses at least four conditions:

1. **Query kind:** a hash map's `O(1)` describes **exact-key lookup**, not `lower_bound/range/min`.
2. **Hash distribution assumptions:** bad collisions can turn hash-map lookup into `O(n)`; resizing also makes individual insertions expensive.
3. **Key cost:** hashing long strings, comparing keys, or evaluating comparators scales with data size; structural Big-O usually assumes those operations take constant time.
4. **Workload:** systems heavy on range queries, sorted iteration, or steady updates face different trade-offs from ID-only read workloads.

Adding buckets and lowering load factor improves **exact lookups** by reducing collisions, yet **never creates ordering**. Even when every bucket has length at most 1, range queries still must inspect keys across the table without an ordered index.

## 17. Common design mistakes

1. **Iterating a hash map and treating the first entry as the minimum key.** Iteration order need not equal key order.
2. **Confusing insertion order with key-sorted order.** `40,10,30` inserted in that order does not become `10,30,40`.
3. **Computing `hash(q)` and checking the next bucket for successor.** Bucket indices have no guaranteed relation to `q+1` or the nearest larger key.
4. **Assuming adding buckets speeds up range queries.** More buckets reduce collisions, yet provide no way to skip out-of-range key regions.
5. **Calling `sorted(map)` on every range query while claiming `O(log n+k)`.** You must include the `O(n log n)` cost of building the sorted key list on every call.
6. **Using `OrderedDict`/insertion-ordered maps as sorted maps.** Insertion-ordered does not mean key-ordered.
7. **Assuming heaps maintain total sorted order.** Heaps enforce only parent–child priority, not efficient general predecessors or range queries.
8. **Using an unbalanced BST and promising `O(log n)` worst case.** A skewed BST can have `O(n)` height.
9. **Thinking balanced search trees automatically give `O(log n)` `rank/select`.** Augmentation such as subtree-size is required for that guarantee.
10. **Secondary index sorted by ID while querying by score.** Indices must be organized by **the field being filtered/sorted**.
11. **Forgetting to update the secondary index on entry edit/delete.** The two query paths fall out of sync.
12. **Not defining comparators for special values or mixed keys.** `None`, `NaN`, collation, and string rules can throw or yield unexpected ordering.
13. **Forgetting the cost of returning `k` results.** No structure can emit `k` entries in fewer than `\Omega(k)` basic output steps.
14. **Treating Big-O as the whole performance picture.** RAM cost, auxiliary space, cache locality, update frequency, and latency stability all matter.

## 18. Testing correctness of order queries

Do not test only `get(id)`. Test **min/max, lower_bound, and range**, including absent keys and updates/deletions:

| State / input | Query | Expectation |
| --- | --- | --- |
| Empty map | `min_key()` | No result; return `Option` or raise per contract |
| `{30,10,20}` | Min/max | `10` / `30` regardless of insertion order |
| `{10,20,30}` | `lower_bound(20)` | `20` |
| `{10,20,30}` | `successor(20)` | `30` |
| `{10,20,30}` | `predecessor(10)` | Absent |
| `{10,20,30}` | Range `[11,29]` | Only `20` |
| `{10,20,30}` | Range `[21,29]` | Empty |
| `{10,20,30}` | Range `[30,20]` | Empty or input error per contract |
| Key `10 → None` present | `lookup(10)` | `Present(None)`, not Missing |
| Update value of `20` | Check sorted keys | Key order unchanged |
| Delete minimum key `10` | New min | `20` |
| Delete middle key | Subsequent range | Deleted key gone |

### 18.1. Cross-checking against a sorted oracle

The following tests `IndexedMap` from Section 13 using Python `dict` as an oracle:

```python
idx = IndexedMap()
oracle = {}

for key, value in [(40, "D"), (10, None), (30, 0), (20, "B")]:
    idx.put(key, value)
    oracle[key] = value

assert idx.validate()
assert idx.min_key() == min(oracle)
assert idx.max_key() == max(oracle)
assert idx.range_items(15, 35) == [
    (k, oracle[k]) for k in sorted(oracle) if 15 <= k <= 35
]

idx.put(30, 99)
oracle[30] = 99
assert idx.lookup(30) == (True, oracle[30])

idx.delete(10)
del oracle[10]
assert idx.validate()
assert idx.min_key() == min(oracle)
assert idx.range_items(0, 100) == [
    (k, oracle[k]) for k in sorted(oracle)
]
```

The test intentionally calls `sorted(oracle)` because the oracle exists solely for **verification**, not production performance. For thorough suites, randomly generate inserts/deletes/updates, verify range/rank/select against a sorted oracle, and check index invariants after every step.

## 19. Practice exercises with hints

**Exercise 1.** With `m=7`, `bucket(k)=k%7`, compute buckets for `10,20,30,40,50`. Does scanning buckets `0` through `6` match ascending key order?

*Hint:* Positions are `3,6,2,5,1`. Scanning buckets cannot produce `10,20,30,40,50`.

**Exercise 2.** A Python `dict` has keys inserted in order `[30,10,20]`. Why is `next(iter(d))` not a reliable way to get the smallest key? Write the right expression.

*Hint:* Iteration order reflects insertion order. `min(d)` returns the smallest key, yet usually costs `O(n)`.

**Exercise 3.** Given `K={10,20,30,50}`, find `predecessor(30)`, `successor(30)`, `lower_bound(31)`, `upper_bound(20)`, and `rank(30)` under 0-based counting.

*Hint:* Results are `20, 50, 50, 30, 2` respectively.

**Exercise 4.** A hash map holds `10^6` keys, and query `[100,101]` matches zero keys. Why does an empty range not let a pure hash map skip most keys?

*Hint:* Buckets carry no order metadata. Proving no key falls in the range generally requires checking stored keys; an ordered index jumps to the boundary and stops quickly.

**Exercise 5.** Compare two strategies for `1000` range queries on a rarely changing map: (a) scan and filter each time; (b) sort keys **once** then use `bisect`.

*Hint:* (a) roughly `O(1000n)` excluding result sorting; (b) `O(n log n + 1000 log n + K)` where `K` is total returned matches. When updates occur, index-maintenance cost must be added.

**Exercise 6.** A system both looks up profiles by `id` and queries ranges by `score`. Why can a sorted index on `id` alone not answer `score` range queries efficiently?

*Hint:* An index comparator must match the field used in range predicates. Use `(score,id)` when multiple profiles can tie on score.

**Exercise 7.** Does a `TreeMap` or balanced BST support `O(log n)` `rank/select` purely from balance, or does it need extra information?

*Hint:* It needs metadata such as subtree sizes to know how many keys precede a node.

**Exercise 8.** When should a heap be used instead of an ordered map? Give an example query where a heap is insufficient.

*Hint:* A heap fits when only the highest/lowest priority item is needed. Querying **all deadlines in an interval** or **a deadline's predecessor** is not answered efficiently by a heap alone.

**Exercise 9.** Compute the time complexity of `range_items(low,high)` in `IndexedMap` and of `put` adding a new key. Why do the two costs differ even though the class uses a hash map?

*Hint:* Range takes `O(log n+k)` via the sorted key list; inserting a new key takes `O(n)` due to shifting elements in the list, even while `dict` lookup stays expected constant.

**Exercise 10.** A secondary index stores `(score,id)`, and a student's score changes from `70` to `90`. State the required update steps and the bug if only the hash-map record is updated.

*Hint:* Remove `(70,id)` from the ordered index, update the record, then insert `(90,id)` (inside a transaction or consistent sync). Skipping the index update causes score range queries to return wrong results.

## 20. Key takeaways

- **Standard hash maps are organized for equality-based key lookup**, holding no global order invariant across buckets or colliding nodes.
- **Physical bucket order**, **insertion order**, **access order**, and **key-sorted order** are distinct concepts. Having insertion order **does not mean** having a sorted map.
- Without an ordered index, **min/max, predecessor, successor, lower_bound, and rank** usually must scan **`O(n)`** keys.
- **Range queries** on a hash map inspect all `n` keys; if sorted output is needed, sorting `k` matches typically adds `O(k log k)`.
- **Balanced BSTs/ordered maps** use ordering invariants for `O(log n)` `lower_bound` and `O(log n+k)` ranges; sorted arrays also read fast yet inserts/deletes can cost `O(n)`.
- **Heaps** fit top-priority access yet do not directly replace ordered maps for range or predecessor queries. **B-trees/B+ trees** generally suit paged storage and large range scans.
- **Hash map + secondary ordered index** serves both exact lookups and range queries, at the cost of extra memory/update work and consistency invariants across both structures.
- No single structure is "fastest" for every query. Choose based on **operations required, query/update frequencies, memory limits, latency, and key-comparison rules**.

Before deciding on a hash table, ask: **"Do I only need to check whether a key exists, or do I also need to know which keys come before/after it and which keys fall inside an interval?"** If the answer includes **min/max, range, rank, predecessor, or sorted traversal**, consider an ordered index, a balanced tree, or a hybrid structure upfront rather than expecting hashing to preserve order.
