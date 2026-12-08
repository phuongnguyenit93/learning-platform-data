# Collisions and Resolution via Linked-List Separate Chaining

Suppose a system uses a **hash table** to look up `studentId → score`. The system computes a bucket index from the key and stores the record in an array. But if two different keys map to the **same position**, where does the second record go? **It must not overwrite the first record**: this phenomenon is called a **hash collision**. One way to handle it is to let each slot of the array hold the **head of a linked list**, storing multiple key–value pairs in the same bucket. That technique is called **separate chaining**.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. Along the path of building foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, learners need to understand **invariants, operations, and time/memory complexity** to choose the right structure. The content below focuses on how collisions arise, how keys sharing a bucket are kept in a linked list, lookup–insert–update–delete operations, load factor, resizing/rehashing, and practical trade-offs.

## 1. From key to bucket position

A hash table with `m > 0` buckets typically has two steps:

1. **Hash function `h(k)`** produces a hash value from key `k`.
2. **Index compression function** maps the hash value into the bucket array, for example:

\[
\operatorname{bucket}(k)=h(k)\bmod m.
\]

When `m = 5` and in a simple example we choose `h(k) = k` for non-negative integer keys:

| Key `k` | `h(k)` | `h(k) % 5` | Bucket |
| ---: | ---: | ---: | ---: |
| 7 | 7 | 2 | 2 |
| 12 | 12 | 2 | 2 |
| 17 | 17 | 2 | 2 |
| 8 | 8 | 3 | 3 |
| 21 | 21 | 1 | 1 |

Three keys `7`, `12`, `17` all go to bucket `2`. **They are not equal**, yet they share the same **storage index**.

```text
                  h(k) % 5
Key 7   ───────────┐
Key 12  ───────────┼────────► bucket 2
Key 17  ───────────┘
```

There are two kinds of overlap to distinguish:

- **Equal hash values:** `h(a) == h(b)` with `a != b`.
- **Equal buckets after compression:** `h(a) % m == h(b) % m`, even though `h(a)` and `h(b)` may differ.

Both can lead to a **bucket collision**. A hash function returning very large integers **cannot guarantee avoiding collisions** when the number of buckets is finite and the key space is larger than the bucket count (*Dirichlet/pigeonhole principle*).

### 1.1. Why can a bucket not be treated as a single element?

If you write:

```text
index = hash(key) % m
buckets[index] = (key, value)
```

then adding `12` after `7` will **overwrite** slot `2`; looking up `7` loses its data even though no deletion occurred. That is no longer a valid map. A **collision-handling policy** is required: separate chaining, open addressing, or another organization. This lesson uses separate chaining.

### 1.2. Role of key comparison

A bucket can hold multiple **different** keys. When searching for `k`, you cannot rely solely on the bucket index or hash value; you must continue comparing the **actual keys** using the chosen equality rule. When searching for `12` in bucket `2`, we must not mistakenly return `7`'s value.

Two keys considered **equal by the map** must not appear as two independent entries; calling `put(k, newValue)` on an existing key **updates** that entry rather than adding a duplicate.

## 2. Separate chaining: an array of linked-list heads

With **separate chaining using singly linked lists**, each bucket stores a reference to the **first node of a list**, or `null` if empty. Each node stores `key`, `value`, and `next`.

```text
    Bucket array, m = 5

      ┌───────────────┐
 [0]  │ null          │
      ├───────────────┤
 [1]  │ head ─────────┼──► [21 | v21 | next=null]
      ├───────────────┤
 [2]  │ head ─────────┼──► [17 | v17] ─► [12 | v12] ─► [7 | v7] ─► null
      ├───────────────┤
 [3]  │ head ─────────┼──► [8  | v8  | next=null]
      ├───────────────┤
 [4]  │ null          │
      └───────────────┘
```

In bucket `2`, the chain `17 → 12 → 7` forms if **`7`, `12`, `17` are inserted at the head of the list** in order. The order of nodes inside a bucket **does not determine** the mapping's meaning; what must hold is that each entry sits in the right bucket and no duplicate keys exist.

### 2.1. Components to store

| Component | Meaning | Cost |
| --- | --- | --- |
| `buckets` | Array of `m` chain-head pointers | `O(m)` memory |
| `Node.key` | Key of the entry | Depends on key size |
| `Node.value` | Corresponding value | Depends on value storage |
| `Node.next` | Link to the next node in the same bucket | One reference per node |
| `size = n` | Total **number of entries**, not number of non-empty buckets | `O(1)` metadata |

The entire structure has **`n` nodes** distributed across `m` buckets. A bucket can be empty or hold many nodes; chain lengths across buckets do not have to be equal.

### 2.2. Linked lists are not mandatory for all "chaining"

The term *separate chaining* denotes the idea that each bucket has its own **separate container for colliding keys**. That container can be a linked list, a small array, or a balanced tree. This lesson picks a **singly linked list** because its invariants, operations, and costs are easy to see; do not infer that every language's hash map is implemented strictly with `next` nodes.

## 3. Invariants of a linked-list hash table

Before writing code, specify what must hold in every valid state.

1. **Valid capacity:** `m = len(buckets) > 0`.
2. **Correct bucket:** every node `u` in chain `buckets[i]` satisfies `bucket(u.key) == i`.
3. **No lost nodes:** traversing from each chain head reaches every entry belonging to that bucket.
4. **No cycles:** each bucket's singly linked chain must terminate at `null`.
5. **Unique keys:** two distinct nodes must not hold keys considered equal under the map's rules.
6. **Accurate count:** `size` equals the **total number of nodes** across all chains.
7. **Consistent lookup:** a key is present if and only if **a node with a matching key** is found in the bucket designated by the hash function.

An additional invariant, critical for every hash map, is:

\[
a = b \quad\Longrightarrow\quad h(a) = h(b).
\]

Two keys considered equal must have equal hashes. The converse **does not hold**: `h(a) == h(b)` **does not** require `a == b`. When using `hash(k) % m`, key comparison and hash function must use compatible rules.

**A key must not mutate properties affecting hash/equality while sitting in the table**, unless the structure has a proper remove–recompute–reinsert mechanism. If a key's hash changes, the old node may sit in a bucket different from where lookup searches, even though its `next` link still exists.

### 3.1. Invariant of an empty bucket

An empty bucket has `buckets[i] = null`. This **does not mean the entire table is empty**: other buckets may still hold entries. The table is empty when `size == 0`; if invariants hold, all chain heads are `null`.

```text
Table m=4, size=0            Table m=4, size=2
[0] null                     [0] null
[1] null                     [1] ─► [1] ─► [5] ─► null
[2] null                     [2] null
[3] null                     [3] null
```

Seeing `buckets[0] == null` alone cannot tell you the table is empty. Similarly, seeing `buckets[i] != null` does not tell you **how many** entries the bucket holds.

## 4. Lookup: scanning the chain at the right bucket

Given `key`, compute `i = hash(key) % m`, then traverse `buckets[i]`:

```text
find(key):
    i = bucket(key)
    node = buckets[i]
    while node != null:
        if equals(node.key, key):
            return Present(node.value)
        node = node.next
    return Missing
```

Example looking up key `12` in bucket `2`:

```text
buckets[2] ─► [17 | v17] ─► [12 | v12] ─► [7 | v7] ─► null
                  ≠12            =12
                                 ▲
                              return v12
```

Do not conclude "key is present" just because the bucket is non-empty; that bucket may hold other keys. Also distinguish a **missing key** from a **valid `None/null` value**: if an entry has `value = None`, lookup must report `Present(None)`, not `Missing`.

If the bucket chain has `L` nodes, lookup inspects at most `L` nodes; aside from hash computation and key comparison cost, time is **`O(1+L)`**. When a bucket is empty, absence is known immediately upon checking the head.

## 5. Insertion and value update

To implement a **map**, `put(key, value)` must distinguish:

- **Key absent:** add **a new node** to the corresponding bucket; `size` increases by 1.
- **Key already present:** update `node.value` on the existing node; **do not add a node**, `size` stays the same.

```text
put(key, value):
    i = bucket(key)
    node = buckets[i]

    while node != null:
        if equals(node.key, key):
            node.value = value
            return UPDATED
        node = node.next

    newNode = Node(key, value, next=buckets[i])
    buckets[i] = newNode
    size = size + 1
    return INSERTED
```

With a singly linked list, **prepending an already-allocated node at the head** takes a constant number of pointer assignments. Yet if **no duplicate keys** are allowed, we still must **search for the key before inserting**, taking `O(L)` in a bucket with `L` nodes. Therefore, do not say every duplicate-checking `put` is `O(1)` worst case just because prepending to a linked list is `O(1)`.

### 5.1. Example distinguishing insertion and update

```text
m=5; bucket(7)=bucket(12)=bucket(17)=2

put(7, "A")
bucket[2]: [7:"A"] → null; size=1

put(12, "B")
bucket[2]: [12:"B"] → [7:"A"] → null; size=2

put(17, "C")
bucket[2]: [17:"C"] → [12:"B"] → [7:"A"] → null; size=3

put(12, "B2")
bucket[2]: [17:"C"] → [12:"B2"] → [7:"A"] → null; size=3
```

The last operation **does not** create a second node `12`, instead changing the value from `"B"` to `"B2"`. Allowing two nodes with key `12` to coexist would make `find(12)` depend on traversal order and violate map semantics.

## 6. Deleting an entry: handling head, middle, and tail properly

To delete `key`, search the corresponding bucket while keeping two references:

- `current`: the node currently being inspected.
- `previous`: the node immediately before `current`, or `null` at the head of the chain.

```text
delete(key):
    i = bucket(key)
    previous = null
    current = buckets[i]

    while current != null:
        if equals(current.key, key):
            if previous == null:
                buckets[i] = current.next
            else:
                previous.next = current.next

            size = size - 1
            detach current from chain; free if ownership requires
            return DELETED

        previous = current
        current = current.next

    return MISSING
```

Cases to watch out for:

| State | Link update | `size` |
| --- | --- | --- |
| Empty bucket | Unchanged | Unchanged |
| Key not in bucket | Unchanged | Unchanged |
| Delete head node | `buckets[i] = oldHead.next` | Decrement by 1 |
| Delete middle node | `previous.next = current.next` | Decrement by 1 |
| Delete tail node | `previous.next = null` (if not head) | Decrement by 1 |
| Delete sole node | `buckets[i] = null` | Decrement by 1 |

For example, before deleting `12`:

```text
buckets[2] → [17] → [12] → [7] → null
              ↑      ↑
           previous current

After:     → [17] ────────→ [7] → null
```

Freeing `current` without relinking `previous.next` can leave a **dangling pointer** or lose trailing nodes. Wrongly setting `buckets[i]=current.next` when deleting a middle node drops earlier nodes from the traversal path.

## 7. Python illustration: integer hash table with linked-list buckets

The example below uses **true `int` keys** (rejecting `bool`, even though `bool` inherits from `int` in Python) and index **`key % bucket_count`** to clearly study collisions. It is neither a general-purpose hash map for all key types nor a hash function suitable against adversarial inputs. **`None`** is allowed as a value. When the load factor exceeds `0.75`, the table doubles bucket count and **rehashes**.

```python
class _Node:
    def __init__(self, key: int, value, next_node=None):
        self.key = key
        self.value = value
        self.next = next_node


class ChainedHashMap:
    def __init__(self, bucket_count: int = 4):
        if type(bucket_count) is not int or bucket_count <= 0:
            raise ValueError("bucket_count must be a positive integer")
        self._buckets = [None] * bucket_count
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def bucket_count(self):
        return len(self._buckets)

    @property
    def load_factor(self):
        return self._size / self.bucket_count

    def _index(self, key: int):
        if type(key) is not int:
            raise TypeError("this example only accepts int keys")
        return key % self.bucket_count

    def find(self, key: int):
        """Return (found, value) to distinguish missing key from Present(None)."""
        index = self._index(key)
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                return (True, node.value)
            node = node.next
        return (False, None)

    def _rehash(self, new_count: int):
        """Change bucket count, relocating nodes by relinking next pointers."""
        if new_count <= 0:
            raise ValueError("new_count must be positive")
        new_buckets = [None] * new_count

        for old_head in self._buckets:
            node = old_head
            while node is not None:
                next_node = node.next    # Save old path first
                new_index = node.key % new_count
                node.next = new_buckets[new_index]
                new_buckets[new_index] = node
                node = next_node

        self._buckets = new_buckets
        # self._size stays unchanged: no entries created or deleted.

    def put(self, key: int, value):
        """True if inserting a new key; False if updating an existing key."""
        index = self._index(key)
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                node.value = value
                return False
            node = node.next

        # Reserve more buckets before an insertion that exceeds 0.75.
        if self._size + 1 > 0.75 * self.bucket_count:
            self._rehash(self.bucket_count * 2)
            index = self._index(key)      # Index may have changed!

        self._buckets[index] = _Node(
            key, value, self._buckets[index]
        )
        self._size += 1
        return True

    def delete(self, key: int):
        """Return (found, old_value); must not confuse old_value=None."""
        index = self._index(key)
        previous = None
        current = self._buckets[index]

        while current is not None:
            if current.key == key:
                if previous is None:
                    self._buckets[index] = current.next
                else:
                    previous.next = current.next

                self._size -= 1
                current.next = None
                return (True, current.value)

            previous = current
            current = current.next

        return (False, None)

    def buckets_view(self):
        """Snapshot data for learning/testing, without returning internal nodes."""
        result = []
        for head in self._buckets:
            chain = []
            node = head
            while node is not None:
                chain.append((node.key, node.value))
                node = node.next
            result.append(chain)
        return result

    def validate(self):
        """Check invariants: O(m+n); call only during debug/test."""
        seen = set()
        count = 0
        m = self.bucket_count
        assert m > 0

        for index, head in enumerate(self._buckets):
            node = head
            while node is not None:
                assert node.key % m == index
                assert node.key not in seen
                seen.add(node.key)
                count += 1
                assert count <= self._size  # Detect cycles or size mismatch
                node = node.next

        assert count == self._size
        return True
```

### 7.1. Running the example with collisions, duplicate keys, and rehash

```python
table = ChainedHashMap(bucket_count=4)

assert table.put(1, "A") is True
assert table.put(5, None) is True
assert table.put(9, "C") is True
assert len(table) == 3
assert table.load_factor == 0.75

# 1, 5, and 9 are all in bucket 1 when m=4.
assert table.buckets_view()[1] == [
    (9, "C"), (5, None), (1, "A")
]

assert table.find(5) == (True, None)  # Key present, value None
assert table.find(13) == (False, None) # Key 13 not present yet

assert table.put(5, "B") is False     # Update, does not increase size
assert len(table) == 3
assert table.find(5) == (True, "B")

assert table.put(13, "D") is True    # 4/4 > 0.75: rehash to m=8
assert table.bucket_count == 8
assert len(table) == 4
assert table.find(1) == (True, "A")
assert table.find(5) == (True, "B")
assert table.find(9) == (True, "C")
assert table.find(13) == (True, "D")

assert table.delete(5) == (True, "B")
assert table.delete(5) == (False, None)
assert table.find(5) == (False, None)
assert table.validate()

# Negative keys are also mapped into 0..m-1 by Python % when m is positive.
assert table.put(-1, "neg") is True
assert table.find(-1) == (True, "neg")
assert table.validate()
```

In the example, `put(13, "D")` **cannot use the old index** after resizing: with `m=4` key `13` belongs to bucket `1`, whereas with `m=8` it belongs to bucket `5`. So `put` recomputes `index` after `_rehash`.

### 7.2. Why must `_rehash` save `next_node` first?

```python
next_node = node.next
node.next = new_buckets[new_index]
new_buckets[new_index] = node
node = next_node
```

If we overwrite `node.next` before saving `next_node`, we **lose the path to the remaining nodes in the old chain**. This is a key rule of singly linked list relinking: **save the next reference before mutating the current link**.

The illustrative code allocates **the new bucket array before altering old nodes**, keeping initial array-allocation failure handling simple. However, if custom hash functions, user hooks, or multithreading are allowed, rehashing can face exceptions or races mid-migration; exception safety and synchronization must be designed separately. Do not treat the demo as a concurrent hash map.

## 8. Hand-tracing a bucket across operations

Consider `m = 5`, `bucket(k)=k%5`, without resizing in the sequence below.

| Step | Operation | Chain in bucket 2 | Total `size` |
| ---: | --- | --- | ---: |
| 0 | Init | `null` | 0 |
| 1 | `put(7,"A")` | `7:A` | 1 |
| 2 | `put(12,"B")` | `12:B → 7:A` | 2 |
| 3 | `put(17,"C")` | `17:C → 12:B → 7:A` | 3 |
| 4 | `find(12)` | Unchanged; returns `B` | 3 |
| 5 | `put(12,"B2")` | `17:C → 12:B2 → 7:A` | 3 |
| 6 | `delete(12)` | `17:C → 7:A` | 2 |
| 7 | `delete(17)` | `7:A` | 1 |
| 8 | `delete(7)` | `null` | 0 |

This illustrates all three deletion cases: **middle node**, **head node**, and **sole node**. Each step maintains `size` equal to total nodes and loses no unrelated entries.

**Lesson from the trace:** a map's `size` counts **unique keys**; updating `12` in step 5 does not change `size`. Deleting an absent key must also not decrement `size`.

## 9. Load factor and chain length: `alpha = n/m`

Notation:

- `n`: number of stored key–value pairs.
- `m`: number of buckets in the array.
- `L_i`: number of nodes in bucket `i`.

The **load factor** of separate chaining is:

\[
\alpha = \frac{n}{m}.
\]

Since `n = \sum_{i=0}^{m-1} L_i`, the **arithmetic average** number of nodes per bucket is exactly `alpha`. This is an **arithmetic average identity**, whether keys are well or poorly distributed. It **does not** guarantee that every bucket holds exactly `alpha` elements.

Examples:

| `n` | `m` | `alpha` | Interpretation |
| ---: | ---: | ---: | --- |
| 4 | 8 | 0.5 | Average 0.5 nodes per bucket |
| 12 | 8 | 1.5 | Average 1.5 nodes; **valid** for separate chaining |
| 80 | 20 | 4 | Average 4 nodes, chains typically longer if hash distributes reasonably |
| 80 | 80 | 1 | Average 1 node, **does not** mean every bucket has exactly one node |

**Separate chaining can have `alpha > 1`**, because each bucket holds multiple nodes. Unlike open-addressing schemes requiring a free physical slot to insert, chaining **is not constrained by `n <= m`**. Even so, a large `alpha` generally makes chain scanning take more steps.

### 9.1. Expected chain length

If each key maps to buckets **nearly independently and nearly uniformly**, chain length at a queried bucket is roughly `alpha` on average (with differences in detail between successful and unsuccessful queries).

- **Unsuccessful lookup:** must check nodes in the target bucket, roughly `alpha` nodes in expectation if the hash distributes uniformly.
- **Successful lookup:** searches for a node in the bucket's chain, still of order `O(1+alpha)` in expectation, with constants depending on insertion order and query distribution.
- **Inserting a new key:** if the key is already known absent, prepending is `O(1)`; if duplicate detection is required, bucket traversal cost is added.
- **Deleting a key:** must locate the node and relink references, so the same order of traversal cost applies.

The **uniform hashing** assumption is critical. If all keys pile into one bucket, even when `alpha` is modest, that chain can still be `n` long.

### 9.2. A low `alpha` does not prove a table is safe from collisions

Suppose `m=1000`, `n=100`, so `alpha=0.1`. If keys are chosen so all satisfy `hash(key)%1000=7`, bucket `7` holds **100 nodes** even though 999 other buckets are empty.

Thus load factor is an **average capacity metric**, not a certificate of `O(1)` for every lookup. Hash function quality, key set, and adversarial defense strategy all shape actual runtime.

## 10. Complexity: expected vs. worst case

Let `L` be the chain length of the bucket being operated on. Assume computing the hash, comparing keys, and allocating a node take `O(1)` under a fixed-size key model.

| Operation | On a bucket of length `L` | Expected under uniform hashing | Worst case under extreme collisions |
| --- | --- | --- | --- |
| Compute bucket index | `O(1)` | `O(1)` | `O(1)` |
| Lookup `find(key)` | `O(1+L)` | `O(1+alpha)` | `O(n)` |
| Duplicate-checking `put` | `O(1+L)` + resize cost if needed | `O(1+alpha)` amortized under geometric resize | `O(n)` for scan; resize can be `O(m+n)` |
| Insert **known-new** key at head | `O(1)` after computing bucket | `O(1)` | `O(1)` excluding resize/allocation |
| `delete(key)` | `O(1+L)` | `O(1+alpha)` | `O(n)` |
| Rehash full table to `m'` buckets | `O(n+m')` | `O(n+m')` | `O(n+m')` when redistributing via head insertion |
| Iterate all entries | `O(m+n)` if scanning entire bucket array | `O(m+n)` | `O(m+n)` |

If `alpha` is kept below a constant by suitable resizing, single operations are commonly described as **expected `O(1)`** (and insertion **amortized** due to occasional rehashes). Yet they are **not worst-case `O(1)`** when keys can collide en masse.

**Note on key cost:** hashing a long string `s` can take `O(|s|)` depending on API/hash caching; comparing two long strings can also take time proportional to string length. The table above isolates **bucket-structure** cost by assuming constant-cost hash/equality. Do not automatically generalize `O(1)` to arbitrarily sized keys.

## 11. Resizing and rehashing: changing bucket count requires recomputing indices

A common policy expands the bucket array when `alpha` crosses a threshold, e.g., `0.75`, `1`, or `2`, depending on design. **There is no single threshold across all libraries.** The Python example in Section 7 uses `0.75` to illustrate multiple cases clearly.

```text
Before: m=4
bucket(1)=1, bucket(5)=1, bucket(9)=1

[0] null
[1] 9 → 5 → 1 → null
[2] null
[3] null

After m increases to 8:
bucket(1)=1, bucket(5)=5, bucket(9)=1

[0] null
[1] 9 → 1 → null  (order may change)
[2] null
[3] null
[4] null
[5] 5 → null
[6] null
[7] null
```

Merely expanding the bucket array while **leaving old chains at their old indices** is wrong: because `hash(key) % new_m` can differ from `hash(key) % old_m`, `find` after resize will go to the new bucket and miss the key.

### 11.1. Proper rehash procedure

1. Allocate `newBuckets` array of `new_m` empty chain heads.
2. Traverse **every** old bucket and every node of each chain.
3. For each node, compute `newIndex = hash(node.key) % new_m`.
4. Attach the node to chain `newBuckets[newIndex]`, or make an equivalent copy per memory management.
5. Once all entries are moved accurately, replace the old array with the new array; `size` stays unchanged.

**Node order within each bucket need not be preserved** if the map contract does not promise iteration order. However, when an object/structure **promises a specific iteration order**, rehashing must respect that rule; do not deduce otherwise from basic separate chaining.

### 11.2. Why can total insertion cost remain low?

If bucket count roughly **doubles** whenever a fixed load threshold is reached, rehashes across a sequence of `N` new-key insertions occur at exponentially growing sizes. Total nodes moved across rehashes is:

\[
O(1+2+4+\cdots+N)=O(N).
\]

Hence **amortized** rehash cost per insertion is `O(1)` in the usual model, given appropriate hashing, node-move, and allocation costs. This **does not eliminate** the `O(n+m')` cost of **a single rehash**; this matters in latency-sensitive applications.

### 11.3. Peak time and memory during resize

Rehashing usually uses a new bucket array of `m'` slots, so during the transition **both old and new bucket arrays** may coexist. Memory temporarily rises by roughly `O(m+m')` for bucket pointers, in addition to `O(n)` node memory. Moving by **relinking nodes** as in our example avoids copying all payloads. If a structure copies each entry, peak memory can be higher.

In concurrent systems, other threads must not traverse buckets being relinked without synchronization. Specialized implementations use locks, striping, incremental migration, or lock-free algorithms with separate proofs; that goes well beyond the lesson's example.

## 12. Comparing separate chaining with open addressing

Collisions do not have to be solved with linked lists. **Open addressing** places entries directly in the bucket array and searches slots via a **probe sequence** such as linear, quadratic, or double hashing.

| Criterion | Linked-list separate chaining | Open addressing |
| --- | --- | --- |
| When two keys share a bucket | Keep both in the bucket's chain | Probe other slots by rule |
| `alpha=n/m` | Can **exceed 1** | Usually must be under 1 to keep free slots (aside from special variants) |
| Deletion | Unlink node from chain | Must manage tombstones or properly repair probe paths |
| Allocation | Can allocate per node | Entries usually sit directly inside the slot array |
| Memory locality | Nodes may scatter, lots of pointer chasing | Often more cache-friendly when well designed |
| Space overhead | `O(m+n)`; each node carries an extra link | Slot array holds entries and metadata |
| Worst-case lookup | Can be `O(n)` | Can also be `O(n)` |
| Resize | Redistribute entries into new bucket array | Reinsert/rehash entries along probe sequences of new array |

Never claim "chaining is always faster" or "open addressing is always faster". Outcomes depend on key/value sizes, hash distribution, probing algorithm, load, deletion frequency, memory, caches, and concrete implementation.

**Core distinction:** separate chaining resolves collisions by giving **each bucket a collection**, here a linked list. Open addressing resolves collisions by **picking another slot in the same array**.

## 13. Choosing hash functions and key equality rules

A hash table is only correct if its parts agree:

```text
key ─► hash(key) ─► bucket index ─► scan chain ─► equals(node.key, key)
```

### 13.1. The `equal ⇒ same hash` rule

If `a` and `b` are treated as equal by the map yet `hash(a)` and `hash(b)` lead to different buckets, `put(a,v)` followed by `find(b)` can **fail to find** the entry. Therefore:

> If two keys are equal under the map's comparator/equality, the hash function must return the same result.

Conversely, two keys with the same hash can still be **different**; this is why `equals` must always be checked along the chain.

### 13.2. Mutable keys and the stale-location problem

In some languages, keys are multi-field objects. Mutating a field participating in `hash` or `equals` after adding to a map can break lookups. Common solutions:

- Use **immutable** keys, such as integers or strings.
- If a key must change, **delete the entry under the old key** and **reinsert under the new key**, under proper ownership and synchronization.
- Do not directly mutate `node.key` without rehashing and handling collision risks with other keys.

### 13.3. Unicode string keys and normalization

Two Vietnamese strings can look identical yet use different code-point sequences, such as a precomposed accented letter vs. base character plus combining mark. If the application wants them to be **the same logical key**, apply **the same Unicode normalization policy** before insertion and lookup. Do not normalize on lookup without normalizing on write, or vice versa. Similarly, case-insensitive comparison must be designed in lockstep with the hash function.

Using a good hash function **does not by itself resolve equality semantics**; conversely, right equality still does not guarantee uniform bucket distribution.

## 14. Safety against adversarial inputs and intentional collisions

With normal well-distributed keys, hash table average lookup can be near `O(1)`. Yet an actor who knows or guesses the hash function can send **many distinct keys targeting the same bucket**. Chains then grow long, operations can cost `O(n)`, and processing `n` duplicate-checking inserts into one bucket can become `O(n^2)` total time.

The illustrative hash `bucket(k)=k%5` has easily crafted collisions:

```text
0, 5, 10, 15, 20, 25, ...
→ all go to bucket 0
```

When a hash table accepts keys from untrusted users, consider:

- **Random-seeded or secret-keyed hashing** to make collisions hard to predict, depending on environment and threat model.
- **Limiting input lengths, entry counts, processing time**, and monitoring abnormal chain lengths.
- **Bucket structures switching to balanced trees** when a chain exceeds a design threshold, given suitable key ordering; some libraries do something similar.
- **Resizing** to reduce `alpha` in normal cases, while remembering: **resizing does not stop an attack whose keys still collide after compression**.

A hash function for a hash table **is not a cryptographic hash function**. Hashing does not hide passwords or verify signatures; conversely, hash-flooding defenses should match real security requirements, not the academic `k%m` integer example.

## 15. Trade-offs in memory, caching, and node lifecycle

Separate chaining has the advantage that inserting or deleting once the location is found usually modifies only **a few links**. However, it pays costs:

1. **Many small allocations:** each node can be a separate object; the allocator must manage many regions.
2. **Pointer overhead:** `next` adds a memory constant per entry, besides key/value and object metadata.
3. **Worse memory locality:** scanning a chain can jump across RAM addresses, causing cache misses compared to contiguous entry arrays.
4. **Fragmentation:** repeated node allocation/deallocation can hurt memory layout.
5. **References and ownership:** after deletion, a node no longer belongs to the table; in native code, freeing a node and reusing its pointer is *use-after-free*. Failing to free when needed leaks memory.

In Python with garbage collection, after detaching a node from a chain, the node can stay alive if another object still references it. Setting `current.next = None` in `delete` ensures the detached node **does not keep the rest of the chain alive** if referenced externally. In C/C++, clearly define who **owns** and frees nodes; setting `buckets[i]=null` does not automatically `delete` orphaned nodes.

### 15.1. Total memory

With `n` entries and `m` buckets:

\[
\operatorname{space}=O(m+n)
\]

excluding key and value contents if they vary in size. Keeping `alpha=n/m` near a positive constant via resize policies usually leads to `m=\Theta(n)` (beyond initial small sizes and edge cases), so total memory can be expressed as `O(n)` in entry count, though constant factors can be significant due to bucket array and per-node overhead.

### 15.2. When to choose another bucket container?

- **Linked list:** convenient link/unlink operations, yet pointer chasing.
- **Small array/vector per bucket:** can reduce individual allocations and improve cache locality; element removal may require shifting.
- **Balanced tree:** suitable when wanting to reduce lookup cost on very long collision chains toward `O(log L)`, at the cost of implementation complexity and comparison requirements.

Changing the bucket container preserves the **bucket array + multiple entries per bucket** idea, while altering time cost, memory cost, and internal invariants.

## 16. Practical applications: submission mapping and processed key sets

### 16.1. Storing submission status by ID

A grading system can maintain `submissionId → result`:

```text
put(102, None)          # Submission received, not yet graded
put(107, 0)             # Graded with score 0
find(102) → Present(None)
find(107) → Present(0)
find(999) → Missing
```

If `102` and `107` share a bucket, separate chaining must keep **both nodes**. When updating `102 → 9`, `put` must locate node `102` in the chain and update its value without creating a second key `102`. **Do not conflate Missing with Present(None)** or treat score `0` as absent.

### 16.2. Hash sets can also use chaining

A hash set only needs to store **keys** without a separate value:

```text
contains(k): search in chain of bucket(k)
add(k):      if k absent, add node holding k
remove(k):   if k present, unlink node
```

The invariants of **right bucket, unique keys, no cycles, and size equal to node count** still hold. When a problem only needs to mark visited vertices in BFS/DFS or processed IDs, a **set** usually expresses intent clearer than a `key → True` map, unless extra state must be attached.

### 16.3. When not to choose a hash table

If you need sorted key iteration, minimum/maximum element queries, or range queries `[a,b]`, a **balanced search tree** is usually more suitable than a pure hash map. If data has very few elements, an array of key–value pairs can be simpler and more economical in practice. If FIFO/LIFO order is required, use a queue/stack accordingly rather than forcing a hash table to support something absent from its contract.

## 17. Common mistakes

1. **Overwriting `buckets[i]` on collision** instead of keeping links to existing nodes.
2. **Using `hash(k)` as proof two keys are equal**; matching hashes do not mean matching equality.
3. **Failing to scan the chain before inserting** when a map requires unique keys, creating two nodes with the same key.
4. **Incrementing `size` when updating the value** of an existing key.
5. **Decrementing `size` when deleting a non-existent key**, making size differ from node count.
6. **Deleting the head without updating `buckets[i]`**, leaving the deleted node as the chain head.
7. **Deleting a middle node without relinking `previous.next`**, losing subsequent nodes.
8. **Rehashing only the bucket array without redistributing nodes** under `new_m`.
9. **Overwriting `node.next` before saving the next node** during rehash, losing the rest of the old chain.
10. **Believing `alpha<1` guarantees zero collisions** or guarantees every chain is short.
11. **Claiming `O(1)` worst-case lookup** without stating uniform-hash assumptions or bucket-length bounds.
12. **Using keys whose hash/equality mutates after insertion**, sending lookups to the wrong bucket.
13. **Confusing `value=None` with a missing key**, causing `find` to misreport.
14. **Not releasing resources after delete/clear**, retaining nodes longer than needed or leaking memory.
15. **Putting the `key % m` example into an application accepting adversarial input** without considering hash flooding.
16. **Modifying chains directly from outside the hash map class**, leaving internal invariants unprotected.

## 18. Testing edge cases

Do not test only keys landing in different buckets. A strong test suite intentionally triggers **collisions** and verifies each case:

| Scenario | Expected result |
| --- | --- |
| Lookup on empty table | `Missing` |
| Lookup absent key in non-empty bucket | `Missing`, does not wrongly return another node |
| Insert multiple colliding keys | All remain retrievable with exact values |
| Insert same key a second time | Only updates value, `size` unchanged |
| Store `None` value | `find` returns `Present(None)`, not `Missing` |
| Delete chain head | Bucket head advances to next node |
| Delete middle node | Preceding/following nodes stay properly linked |
| Delete tail node | Previous node's `next` becomes `null` |
| Delete sole node | Bucket returns to `null` |
| Delete absent key | Map and `size` unchanged |
| Resize right upon crossing threshold | All keys found in new buckets, `size` preserved |
| Negative integer keys | Index in `0..m-1` under Python modulo |
| Create long collision chain | No cycles or lost nodes; latency growth measurable |

### 18.1. A fixed collision test

```python
table = ChainedHashMap(bucket_count=8)
keys = [2, 10, 18, 26, 34]  # All satisfy k % 8 == 2

for k in keys:
    assert table.put(k, k * 10)
    assert table.validate()

assert len(table) == 5
for k in keys:
    assert table.find(k) == (True, k * 10)

# Delete a middle node, then delete the remaining nodes.
assert table.delete(18) == (True, 180)
assert table.validate()

for k in [2, 10, 26, 34]:
    assert table.delete(k)[0] is True
    assert table.validate()

assert len(table) == 0
assert all(chain == [] for chain in table.buckets_view())
```

This test sets `size=5`, `m=8`, `alpha=0.625`, so no rehash occurs since the code threshold is `0.75`. It tests operations cleanly on **a long chain**. Testing rehash separately helps catch bucket-migration and index bugs.

### 18.2. Cross-checking against a reference model

In Python, `dict` can serve as an **oracle model** for an integer hash table:

```text
1. Randomly generate put(key, value), find(key), delete(key).
2. Update reference dict under the same rules.
3. After each step, compare (found, value), size, and all keys.
4. Call validate() to verify right buckets, no duplicate keys,
   total nodes = size, and no cycles.
```

Intentionally include a key set colliding under the current modulo, insert/update/delete `None`, try negative integers, and trigger multiple resizes. `validate()` scans the entire `m+n`, so call it only in tests/debugging; calling it after every `put` in production would erase fast lookup benefits.

## 19. Practice exercises

**Exercise 1.** With `m=7`, `h(k)=k`, which buckets do keys `8, 15, 22, 9, 16` go into? If always inserting at the head of a chain, draw the bucket array after adding them in that order.

*Hint:* `8,15,22` all go to bucket `1`, while `9,16` go to bucket `2`. The chain in bucket `1` from head is `22→15→8`; bucket `2` is `16→9`.

**Exercise 2.** The table above already holds key `15` with value `"B"`. If `put(15, "B2")` executes, do `size` and the chain's node count change?

*Hint:* `size` stays unchanged; only the value on key `15`'s node is updated.

**Exercise 3.** A bucket is `K3 → K2 → K1 → null`. Describe the link updates when deleting from the initial state: (a) `K3`, (b) `K2`, (c) `K1`, (d) sole node.

*Hint:* Deleting head updates head; deleting middle/tail links `previous.next` past the deleted node; deleting sole node sets head to `null`.

**Exercise 4.** Compute load factor when `n=18`, `m=6`. Is chaining valid? Can we conclude every chain has length 3?

*Hint:* `alpha=3`, chaining remains valid. That gives only the **average** per bucket, not each bucket's distribution.

**Exercise 5.** With `m=4`, which bucket does entry `key=13` sit in? If rehashed to `m=8`, which bucket must it move to? Why does resizing only the array fail?

*Hint:* `13%4=1`, `13%8=5`. `find` after resize searches bucket `5`, so the entry must be moved there.

**Exercise 6.** Suppose `n=100`, `m=1000`, and all keys collide in bucket `7`. What is the worst-case search time in that bucket? Does increasing `m` guarantee fixing it?

*Hint:* `O(n)` because up to 100 nodes must be scanned. Increasing `m` does not guarantee fixing it if keys keep colliding under the new compression; inspect the hash and input model.

**Exercise 7.** Why is `old_next = node.next` needed before relinking a node into `newBuckets` during rehash?

*Hint:* Replacing `node.next` first loses the pointer to the rest of the old chain, leaving some entries unmigrated.

**Exercise 8.** Design `find(k)` allowing `None` to be stored as a value. Why is returning `None` directly insufficient?

*Hint:* Because `Missing` and `Present(None)` must be distinguishable. Use `(found, value)` or a union `Missing | Present(value)`.

**Exercise 9.** Compare memory locality of linked-list chaining and open addressing when element count is large. Without knowing key traits and deletion frequency, can you claim one is always faster?

*Hint:* Linked lists can cause pointer chasing; open addressing usually places data closer together. Yet collision, deletion, hashing, resize, and cache costs depend on workload; real benchmarks are needed.

**Exercise 10.** A system accepts Unicode `username` keys. Two visually identical names have different code-point representations. What must be specified before using a hash map?

*Hint:* Normalization rules and equality consistent with hashing; homoglyph defense and authentication are separate concerns not solved automatically by hashing.

## 20. Key takeaways

- **Collisions** occur when distinct keys map to the **same bucket**; they do not mean the keys are equal.
- **Linked-list separate chaining** stores **a chain of nodes per bucket**; each node holds `key`, `value`, `next`.
- **Main invariants:** unique keys, every node in the right bucket, acyclic chains, reachable entries, and `size` equals total node count.
- **Lookup** must still compare keys at each node in the bucket; `hash(a)==hash(b)` does not guarantee `a==b`.
- **Insertion** can prepend in `O(1)` once the key is known absent, yet a map's `put` must search for duplicate keys first. **Updating** an existing key does not increase `size`.
- **Deletion** must update the chain head or `previous.next` properly; deleting an absent key must not alter the structure.
- **Load factor** `alpha=n/m` is the **average** chain length per bucket; it can exceed 1 with chaining and does not guarantee every chain is short.
- Under uniform hashing and controlled `alpha`, lookup/insert/delete typically run in **expected `O(1)`** time; extreme collisions can still reach **`O(n)`**.
- **Rehashing** must recompute buckets for **every entry** under the new bucket count; one rehash costs `O(m'+n)`, yet geometric growth achieves good amortized cost.
- **Memory** of chaining is `O(m+n)` plus payloads; linked-list overhead, cache locality, key stability, and adversarial collision defense all affect design choice.

When evaluating a hash table under collisions, do not stop at "hash tables are `O(1)`". Ask **how the hash spreads keys, how many nodes a bucket holds, whether operations must check duplicate keys, when rehashing happens, and what occurs in the worst case**. Those questions turn the hash table concept into a data structure with crisp invariants and predictable performance.
