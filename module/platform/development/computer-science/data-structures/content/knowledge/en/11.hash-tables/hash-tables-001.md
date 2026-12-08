# The Idea of Mapping Keys to Storage Locations Using a Hash Function

Suppose a warehouse has hundreds of thousands of product codes and needs to answer the question: "How many units of code `SKU-104` are currently in stock?". If the data is stored in an unsorted list, the program may have to scan through a great many records before finding the code to look up. A **hash table** takes a different approach: it uses a **hash function** to turn the key into locating information, so it usually only has to inspect a small region in memory.

What matters is that a hash function **does not promise each key its own separate location**. Many different keys can be mapped to the same bucket or initial slot. A hash table only works correctly if it **handles collisions** and uses **key comparison** to distinguish keys that share the same hash code.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time and memory complexity to choose the right structure for a problem. Here, we clarify the exact mapping chain **key → hash value → storage location**, how lookups and updates work, and the assumptions behind expected `O(1)` time.

After this lesson, you will be able to:

- Distinguish a **key**, a **hash value**, a **bucket/slot index**, and a **key–value record**.
- Explain why different keys can collide and why equality comparison is still necessary.
- Trace lookup, insertion, update, and deletion with **chaining** and **open addressing**.
- Interpret the **load factor** `α = n/m`, table expansion, and **rehashing**.
- State the correctness invariants of a hash table, especially the condition "equal keys must have equal hashes".
- Analyze expected cost, worst-case cost, hash computation cost, and memory.
- Properly use Python's `dict`/`set` or C++'s `std::unordered_map`/`std::unordered_set` for key-based lookup.

## 1. The problem to solve: from key to data

Given a collection of `(key,value)` pairs, for example:

```text
("SKU-104", 12)
("SKU-205",  7)
("SKU-308", 23)
```

We want to support at least:

- `put(key,value)`: store a new pair or update the value corresponding to an existing key.
- `get(key)`: find the value corresponding to a key; report absence if the key has not been stored.
- `contains(key)`: check whether the key is present.
- `erase(key)`: remove the key's pair.

This is the interface of the **Map/Dictionary ADT**. A hash-table-based **Set** can use the same locating mechanism while only needing to record the presence of the key, without necessarily attaching a separate value.

If the data is just an unsorted array of records, `get(key)` can take `O(n)` comparisons in the worst case. If the array is sorted by key, binary search achieves `O(log n)` comparisons and index accesses, but insertion/deletion may require shifting elements. A hash table designs a **short path to the region to search** by using a hash.

### 1.1. Do not think of a hash as a direct memory address

We often say "the hash function maps a key to a location", but to describe it accurately we need to separate the steps:

```text
Key k
   |
   v
Hash function H(k)         -- an integer / hash code
   |
   v
Map to table range         -- e.g., index = H(k) mod m
   |
   v
Bucket or storage slot     -- check key, handle collisions
   |
   v
Value associated with key k
```

Let `m` denote the number of buckets/initial slots in the table. In a simple model, the starting location is:

\[
\operatorname{index}(k)=H(k)\bmod m,\qquad 0\leq \operatorname{index}(k)<m.
\]

In real implementations, many tables use bit mixing, bit masking, or probing schemes instead of this exact modulo formula. The formula above is **a teaching model**, not a requirement that every hash table must follow.

**Nor is a bucket index the physical address of the record.** With chaining, a bucket holds a reference to a chain of nodes or a storage area for entries. With open addressing, an initial bucket can lead to another slot after probing. How memory is organized belongs to **data representation**.

## 2. From hash function to bucket: a concrete example

Suppose keys are non-negative integers, the table has `m=7` buckets, and we choose a simple example:

\[
H(k)=k,\qquad \operatorname{index}(k)=k\bmod 7.
\]

For the keys `10,17,24,5`:

| Key `k` | `H(k)` | `H(k) mod 7` | Initial bucket |
| ---: | ---: | ---: | ---: |
| 10 | 10 | 3 | 3 |
| 17 | 17 | 3 | 3 |
| 24 | 24 | 3 | 3 |
| 5 | 5 | 5 | 5 |

Three **different** keys `10`, `17`, and `24` all go to bucket `3`: that is a **collision**. Colliding does not turn the keys into the same key; they can still be associated with three different values.

```text
Bucket 0:  —
Bucket 1:  —
Bucket 2:  —
Bucket 3:  (10, "A") -> (17, "B") -> (24, "C")
Bucket 4:  —
Bucket 5:  (5, "D")
Bucket 6:  —
```

The diagram above uses **separate chaining** (each bucket has a chain of pairs). It only illustrates one way to resolve collisions; another table might store pairs in a sub-array, or use **open addressing** to place them in other slots.

### 2.1. A good hash does not mean "never collides"

If the key domain has more than `m` possible values and each key must go to one of `m` buckets, by the *pigeonhole principle*, different keys will exist that share a bucket. Even with a good hash function, collisions can still occur.

The goal of a hash function is usually to **spread keys evenly enough across the bucket range** under the assumed data distribution, so that not too many keys must be checked during a lookup. A hash function does not need to be reversible back to the key and does not need to preserve key order: two arithmetically close keys can end up far apart in the table.

**Distinction:** `H(a)=H(b)` **does not imply** `a=b`. The relation that must hold goes in the opposite direction:

\[
a=b \quad\Longrightarrow\quad H(a)=H(b).
\]

If two equal keys receive two different hashes, looking up a stored key may go to a different region and fail.

## 3. Invariants and logical specification of a hash table

Let the logical state of a Map be a finite mapping `M` from key set `K` to value set `V`. Each key has **at most one current value**:

\[
M:K\rightharpoonup V.
\]

This is a partial mapping: not every key in the domain currently has a record.

One way to specify the operations:

| Operation | Case | Expected result |
| --- | --- | --- |
| `put(k,v)` | `k` not present | Add a new pair; size increases by 1 |
| `put(k,v)` | `k` already present | Update value to `v`; do not add a duplicate key |
| `get(k)` | `k` present | Return the exact value associated with `k` |
| `get(k)` | `k` not present | Return the "not found" indicator per the contract |
| `contains(k)` | Any | Return `true` if and only if the key exists |
| `erase(k)` | `k` present | Remove the record; size decreases by 1 |
| `erase(k)` | `k` not present | Do not modify the table |

The logical invariant **no two records have equal keys** is maintained by `put`: before adding a new entry, it must check whether that key already exists.

### 3.1. Minimal representation invariants

Beyond uniqueness at the Map level, a hash table needs:

1. **Consistent locating:** how hash/index are computed on lookup must match how they were computed on insertion, or the rehashing mechanism must move records to the right new positions.
2. **Distinguishing collisions:** when multiple keys share a bucket or probe sequence, **equality** must be checked, not just hash comparison.
3. **No missed entries:** the search path from the initial bucket must reach an existing key if there are no unsynchronized concurrent updates.
4. **Accurate counting:** `size` is the number of distinct keys currently stored, not the number of non-empty buckets.
5. **Stable key lifecycle:** the properties that determine a key's hash and equality must not be modified in a way that breaks locating while the key is still in the table.

For instance, after inserting `(17,"B")` into bucket `3`, searching for `17` must inspect the entries in bucket `3` until it encounters a key equal to `17`, and then return `"B"`. Returning `"A"` immediately just because `10` also belongs to bucket `3` is wrong.

## 4. Resolving collisions with separate chaining

With **separate chaining**, each bucket holds a collection/chain of entries that share the same initial hash index. It can be organized with a linked list, a small array, or another structure; conceptually, the operations work as follows.

**Lookup `get(k)`:**

1. Compute `i = index(k)`.
2. Traverse the entries in bucket `i`.
3. Compare the **actual key** with `k`; if equal, return the value.
4. If the entire bucket is traversed with no match, report absence.

**Insert/update `put(k,v)`:** find the bucket and key as above; if the key is present, update the value; otherwise, append/add a new entry to the bucket.

**Delete `erase(k)`:** find the entry with key equal to `k` in the bucket and remove that entry; do not remove other colliding entries.

For example, when calling `get(17)` on the diagram in Section 2:

```text
index(17) = 3
bucket 3:
  compare key 17 with 10 -> not equal
  compare key 17 with 17 -> equal -> return "B"
```

**Correctness** does not depend on the entries in a bucket being sorted; **time** depends on the number of entries that must be traversed.

### 4.1. Minimal Python implementation for integer keys

The following example uses a list of buckets, each holding `(key,value)` pairs. The locating function `key % capacity` is chosen for ease of tracing; it corresponds to using an integer key as its own hash code in the simple model. To avoid duplicate keys, `put` searches for and updates any existing pair before adding.

```python
class ChainedIntMap:
    """Educational hash map: int keys, str values."""

    def __init__(self, capacity: int = 7) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(capacity)
        ]
        self._size = 0

    def _index(self, key: int) -> int:
        return key % len(self._buckets)

    def _resize(self, new_capacity: int) -> None:
        new_buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(new_capacity)
        ]
        for bucket in self._buckets:
            for key, value in bucket:
                new_buckets[key % new_capacity].append((key, value))
        self._buckets = new_buckets
        # _size is unchanged: only moves positions, adds no keys.

    def put(self, key: int, value: str) -> bool:
        """True if a new key was added; False if an existing key was updated."""
        bucket = self._buckets[self._index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return False

        bucket.append((key, value))
        self._size += 1
        if self._size * 4 > len(self._buckets) * 3:
            self._resize(len(self._buckets) * 2)
        return True

    def get(self, key: int) -> str | None:
        """Return None if key is absent; stored values are restricted to str."""
        for stored_key, value in self._buckets[self._index(key)]:
            if stored_key == key:
                return value
        return None

    def erase(self, key: int) -> bool:
        bucket = self._buckets[self._index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(i)
                self._size -= 1
                return True
        return False

    def size(self) -> int:
        return self._size


table = ChainedIntMap(capacity=7)
assert table.put(10, "A") is True
assert table.put(17, "B") is True
assert table.put(24, "C") is True
assert table.put(5, "D") is True
assert table.size() == 4

assert table.get(17) == "B"   # Even though it collides with 10 and 24.
assert table.get(31) is None # Also goes to bucket 3, but does not exist yet.

assert table.put(17, "B2") is False  # Update only.
assert table.size() == 4
assert table.get(17) == "B2"

assert table.erase(17) is True
assert table.erase(17) is False
assert table.size() == 3
assert table.get(10) == "A"
assert table.get(24) == "C"

# Add more keys to exceed load factor 0.75 and trigger _resize.
assert table.put(31, "E") is True
assert table.put(12, "F") is True
assert table.put(19, "G") is True
assert table.get(31) == "E"
assert table.get(12) == "F"
assert table.get(19) == "G"
```

In this code, `_resize` reallocates the bucket array and redistributes **all existing keys** according to `new_capacity`. The name `rehash` usually refers to the process of recomputing locations and re-placing entries when the table structure changes.

**Limitations of the example:** `key % capacity` is not a hash function resistant to bad distributions or adversarial keys; keys with specific structure can collide en masse. The implementation uses lists as buckets, so removing an entry in the middle of a bucket also has to shift elements in the list. This is a model to explain mapping and invariants, not an optimized hash table for a production system.

### 4.2. Worst case of chaining

If all `n` keys land in **the same bucket**, searching for the last key or an absent key requires checking `Θ(n)` entries:

```text
bucket 3: k1 -> k2 -> k3 -> ... -> kn
                                       ^
                           lookup kn: may scan n keys
```

Therefore, "hash table lookup is `O(1)`" is an unqualified statement. For chaining under a near-uniform hashing assumption, average bucket length is small; yet in the worst case, lookup can still be `O(n)`.

## 5. Resolving collisions with open addressing

**Open addressing** uses **the slots inside a single table array itself** to place records. If the initial slot is already occupied by another key, the algorithm **probes** other slots along a prescribed sequence.

A simple rule is **linear probing**:

\[
\operatorname{probe}(k,t)=(H(k)+t)\bmod m,\qquad t=0,1,2,\ldots
\]

Suppose `m=7`, all slots are initially empty, and we insert `10,17,24,5` in order:

| Key | Initial slot | Slots checked in order | Actual slot used |
| ---: | ---: | --- | ---: |
| 10 | 3 | 3 empty | 3 |
| 17 | 3 | 3 has 10; 4 empty | 4 |
| 24 | 3 | 3 has 10; 4 has 17; 5 empty | 5 |
| 5 | 5 | 5 has 24; 6 empty | 6 |

State:

```text
index:  0    1    2    3     4     5     6
slot:   —    —    —   (10)  (17)  (24)   (5)
```

To find `24`, the program **cannot just read slot 3**. It must follow the same probe sequence: slot `3` has a different key, slot `4` has a different key, slot `5` equals `24`.

### 5.1. Why must keys be checked at each slot?

The same probe sequence can serve multiple keys. If the program stopped at the first occupied slot and returned its value immediately, it would confuse colliding keys. The search termination conditions are typically:

- **Found a slot holding a key equal to the target:** found.
- **Found a slot that has never been used:** in an unbroken linear probing model, the key cannot lie further down this probe sequence.
- **Checked the full span of the probe sequence:** conclude absent or table full depending on the operation.

A slot that once held a key and was then deleted is **not the same** as a slot that was never used. If `17` is deleted from slot `4` and slot `4` is turned into "unused empty", searching for `24` could stop early at slot `4` and miss `24` at slot `5`.

### 5.2. Tombstones and deletion

One solution is to use three slot states:

1. **EMPTY:** has never held an entry; search can terminate as not found.
2. **OCCUPIED:** currently holds a key–value pair.
3. **DELETED/TOMBSTONE:** once held an entry that was deleted; **must continue probing** during lookup.

```text
After deleting 17:
index:  0    1    2    3      4          5      6
slot:   —    —    —   (10)  TOMBSTONE   (24)    (5)

Lookup 24: check 3 -> pass tombstone 4 -> find 24 at 5.
```

Tombstones can also be reused on insertion, but insertion must search far enough to ensure there is no **duplicate key at a slot appearing later** in the probe sequence. When too many tombstones accumulate, the program may need to rebuild the table to maintain performance.

Other schemes include **quadratic probing** and **double hashing**. They change the probing order and have their own correctness conditions; not every step formula visits every slot. Linear probing in particular suffers from **primary clustering**: contiguous runs of occupied slots make subsequent lookups and insertions longer.

### 5.3. Chaining and open addressing cannot swap deletion rules

| Property | Separate chaining | Open addressing |
| --- | --- | --- |
| Where records are stored | Each bucket holds multiple entries, e.g., a chain or small array | Entries live inside the table slots themselves |
| On collision | Add to the bucket and compare keys on lookup | Follow probe sequence to a suitable slot |
| Deletion | Remove the matching entry from the bucket | Must keep search paths valid, e.g., tombstones or proper shifting/rehashing |
| When table load is high | Buckets grow longer, lookups cost more | Probe chains grow long, may need more empty slots |
| Memory | Bucket array plus entry storage | Slot array plus state metadata |
| Memory locality | Depends on how buckets/nodes are stored | Often benefits from contiguous slot array |

Both strategies rely on **the same principle of using a hash to determine the starting region**, but their representation invariants are very different.

## 6. Load factor `α` and when to expand

Let:

- `n`: number of currently existing key–value pairs.
- `m`: number of buckets (for chaining) or storage slots (for open addressing).
- `α=n/m`: **load factor**.

With `n=4`, `m=7`:

\[
\alpha=\frac{4}{7}\approx 0.571.
\]

The load factor indicates how heavily the table is utilized, but its interpretation depends on the collision strategy.

### 6.1. Chaining

Each bucket can hold multiple keys, so `n` can exceed `m` and `α` can be **greater than 1**. Assuming keys are spread fairly evenly across buckets, the average number of entries per bucket is `α`; searching a bucket typically takes time proportional to that count.

When `α` grows too high, bucket inspection time increases. The table can increase `m` and then redistribute all `n` keys to reduce average bucket length.

### 6.2. Open addressing

Each primary slot holds at most one live record, so the number of records `n` does not exceed the number of slots `m`. For efficient probing, the table must usually keep a large enough fraction of empty slots; as `α` approaches 1, probe sequences can become very long.

If tombstones are used, looking only at `n/m` can **underestimate how much deleted slots obstruct probing**. Some implementations track the number of ever-used slots or the tombstone count to decide when to rebuild the table.

There is no single load threshold that is right for every kind of hash table. The appropriate threshold depends on the collision strategy, memory characteristics, keys, actual data, and latency targets.

## 7. Rehashing: a key's location can change even when the key does not

When expanding a table from `m` to `m'` buckets, initial positions must be recomputed:

\[
\operatorname{index}_{\mathrm{new}}(k)=H(k)\bmod m'.
\]

For example, when moving from `m=7` to `m'=13`:

| Key | Location with 7 buckets | Location with 13 buckets |
| ---: | ---: | ---: |
| 10 | 3 | 10 |
| 17 | 3 | 4 |
| 24 | 3 | 11 |
| 5 | 5 | 5 |

Three keys that used to collide in bucket `3` may be separated. However, resizing the table **does not guarantee all collisions disappear**: other keys can still share a new bucket, or the new distribution may have issues.

**Rehashing** typically consists of:

1. Allocating a new bucket/slot array.
2. Iterating through every existing record.
3. Computing the position in the new table and reapplying the collision-resolution strategy.
4. Completing the switch to the new table and freeing or reusing the old region per the contract.

In a model where processing each key takes constant time, a rehash typically takes `O(n+m')` operations when accounting for initializing the new array, with `n` records and `m'` new slots. If `m'=Θ(n)`, this is often summarized as `O(n)`.

### 7.1. Why does inserting one entry sometimes take `O(n)`?

A normal `put` only searches a bucket or probes a few slots. But if that operation pushes the load factor past the threshold and triggers a rehash, the program may have to relocate all `n` entries. Thus **a single insertion** can take linear time.

If the table uses a geometric growth policy (for example, increasing size by a factor greater than 1) and appropriate distribution/hash assumptions hold, reallocation costs can be amortized across many operations: insertion can achieve `O(1)` **expected amortized** time. You must not replace this statement with "every insertion is guaranteed `O(1)`".

### 7.2. Rehashing and element handles

When a table reorganizes, **bucket locations, probe paths, and iteration order** can change. Therefore:

- Do not store a bucket index as a **stable identifier** for a key.
- Iterators may be invalidated after a rehash, depending on the container.
- Validity rules for **pointers/references** to elements are not necessarily the same as iterator rules. For example, in C++ `std::unordered_map`, rehashing invalidates iterators but does not invalidate references or pointers to surviving elements. Deleting the element itself still invalidates handles to it.

Therefore, read the specific API contract; do not claim that every element's address in every hash table changes after a rehash.

## 8. Why is lookup "usually `O(1)`" but not guaranteed?

In hash table analysis, assumptions play the decisive role:

1. Computing a key's hash, locating a bucket/slot, checking equality, and accessing a memory location have appropriate cost.
2. The hash spreads keys well enough, or uses a suitable randomized hashing model.
3. The load factor is kept within a suitable range by an allocation/rehashing policy.
4. Keys are not mutated in ways that break hash/equality while in the table.

### 8.1. Separate chaining: by bucket length

With chaining, if each bucket holds `α=n/m` elements on average and key distribution is sufficiently uniform, a lookup has **expected** cost around:

\[
O(1+\alpha).
\]

If `α=O(1)` is maintained, the expected bound is `O(1)`. If `n` keys all land in one bucket, finding the last key or an absent key can require `Θ(n)` comparisons.

### 8.2. Open addressing: by number of probed slots

With open addressing, lookup length depends on how many slots must be probed before encountering the key or a valid termination slot. In a suitable uniform hashing model with load factor kept below 1 by a constant margin, **expected** time for lookup/insert can be `O(1)`.

However, uneven key distribution, clustering, too many tombstones, or a nearly full table can make probe counts large. For a table with `n` entries, the worst case of a search can reach `O(n)` or `O(m)` steps, depending on table design and state.

### 8.3. Do not forget the cost of the key itself

If the key is an integer fitting in one machine word, hashing and comparison are usually modeled as `O(1)`. For a string key of `L` characters, computing the hash may need to read `Θ(L)` characters, and comparing two keys may have to inspect many characters.

Thus, even when the number of buckets/slots to probe is constant in expectation, **the total time of `get("very-long-string")`** is not necessarily constant in key length. In analysis, state clearly whether key size is fixed or counted as part of the input.

### 8.4. Summary table

| Operation | Hash table with good distribution, managed load | Possible worst case |
| --- | --- | --- |
| Key lookup `get/contains` | `O(1)` expected, if key hash/equality treated as constant | `O(n)` with heavy collisions (or by probe count) |
| Key insert `put` | `O(1)` expected, usually amortized across rehashes | `O(n)` or more when rehashing/reorganizing |
| Key delete `erase` | `O(1)` expected | `O(n)` when scanning a long collision sequence |
| Iterate all `n` entries | `Θ(n)` entries to process, may have bucket/slot scanning cost | Depends on slot/bucket count and organization |
| Rehash to `m'` slots | `O(n+m')` including slot initialization and redistribution | Plus actual hash/equality and allocation costs |
| Table memory | Usually `O(n+m)` slots/buckets plus entries, if `m` managed with `n` | Overhead can be large if table is kept too sparse |

The bounds in the table are not promises about every library: some implementations use auxiliary structures or special strategies to limit collisions. For concrete guarantees, read the container's documentation and corresponding cost model.

## 9. Hash/equality consistency requirement

### 9.1. Equal keys must hash alike

For a structure using equality `eq(a,b)` and hash function `H`:

\[
eq(a,b)=\mathrm{true}\quad\Longrightarrow\quad H(a)=H(b).
\]

If `H(a)=H(b)`, two keys **can still be different** and must be distinguished using `eq`.

For example, if two users are considered the same identity when they share the same `tenant_id` and `user_id`, then both hash and equality must be based on that **same key meaning**.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserKey:
    tenant_id: int
    user_id: int


scores: dict[UserKey, int] = {}
scores[UserKey(1, 42)] = 10
scores[UserKey(1, 42)] = 15  # Updates equal key.
scores[UserKey(2, 42)] = 20  # Different tenant, different key.

assert len(scores) == 2
assert scores[UserKey(1, 42)] == 15
assert scores[UserKey(2, 42)] == 20
```

`@dataclass(frozen=True)` helps keep key fields from being modified through the normal API. If a key field points to a complex mutable object or `__hash__`/`__eq__` are custom-written incorrectly, key stability still needs to be checked.

### 9.2. Do not mutate a key while it is in the table

Suppose an object has been stored in a bucket computed from `id=42`. If the application mutates `id` on **the very object serving as the key** to `99`, a subsequent lookup may go to a different bucket. Depending on the language and implementation, the table may fail to find the object or violate invariants.

Safe principle: **use keys with immutable identity**. When you need to change an identifier, delete the pair under the old key and insert under the new key via the appropriate API. If a business record has attributes that change continuously, separate the **stable key** from the **mutable value** stored in the map.

### 9.3. Do not use hash values as persistent keys

Hashes are generally not unique, and some runtimes **randomize hash seeds across runs**. In Python, the `hash()` value of certain types like strings can change between processes. An in-memory hash table can use this hash value internally, but an application should not store it as a **permanent ID** or assume old bucket indices remain meaningful after a restart.

A hash table's hash function is generally **not a cryptographic hash**. Storing passwords, authenticating content, or preventing message tampering uses separate security algorithms and protocols; do not replace them with `key % m` or the language's `hash()`.

## 10. Python `dict` and `set`: using hash tables via ADT

Python `dict` provides a mapping from hashable keys to values; `set` provides membership for hashable elements. Key-based operations are a convenient way to use the hash table idea without managing buckets yourself.

### 10.1. Map with `dict`

```python
stock: dict[str, int] = {}
stock["SKU-104"] = 12
stock["SKU-205"] = 7
stock["SKU-104"] = 15      # Updates value, does not create a second key.

assert len(stock) == 2
assert stock["SKU-104"] == 15
assert stock.get("SKU-999") is None
assert "SKU-205" in stock

removed = stock.pop("SKU-205")
assert removed == 7
assert "SKU-205" not in stock
```

**Note about `None`:** if `None` itself is allowed as a value, `stock.get(k) is None` cannot distinguish "key absent" from "key present with value `None`". In that case, use `k in stock`, a dedicated sentinel, or an API with a separate presence flag.

Python `dict` currently preserves **insertion order** by language contract, but that is a property of the **Python API**, not a universal property of all hash maps. Changing the value of an existing key does not make it a new key; nor is key order lexicographical sorted order.

### 10.2. Set: only need to know whether an element exists

```python
processed_ids: set[str] = set()
for event_id in ["E01", "E02", "E01", "E03"]:
    if event_id not in processed_ids:
        processed_ids.add(event_id)

assert processed_ids == {"E01", "E02", "E03"}
assert len(processed_ids) == 3
```

For `set`, adding an already-present value again does not increase the element count. Storage does not necessarily preserve insertion order; if you need to preserve original event order, combine a Set with a result list in first-seen order.

### 10.3. Practical limitations and pitfalls

- Do not use a mutable `list` as a `dict` key or `set` element in Python; it is not hashable by default.
- Do not arbitrarily modify attributes that determine hash/equality on a stored key object.
- Do not infer **guaranteed** `O(1)` lookup time from the `dictionary[key]` syntax; bounds depend on model and implementation.
- Do not use key hashes to assert two objects are equal: you must check equality.
- If multiple threads/processes operate concurrently on the data, multi-step "check-then-write" is not automatically atomic; proper synchronization is required.

## 11. C++ `std::unordered_map` and API contract boundaries

In C++, `std::unordered_map<Key,T>` provides a table mapping keys to values; `std::unordered_set<Key>` provides a set of unique keys. Unlike `std::map`, which is organized by key order, containers with `unordered` in the name do not provide sorted iteration order.

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> stock;
    stock.emplace("SKU-104", 12);
    stock.emplace("SKU-205", 7);

    auto [it, inserted] = stock.emplace("SKU-104", 99);
    assert(!inserted);            // emplace does not update an existing key.
    assert(it->second == 12);

    stock.insert_or_assign("SKU-104", 15); // Update or insert new.
    assert(stock.at("SKU-104") == 15);

    auto found = stock.find("SKU-205");
    assert(found != stock.end());
    assert(found->second == 7);

    stock.erase("SKU-205");
    assert(stock.find("SKU-205") == stock.end());

    stock.reserve(100);           // May cause rehash.
    assert(stock.at("SKU-104") == 15);
}
```

Several API differences worth remembering:

- `emplace` does not replace the value when the key already exists; use `insert_or_assign` if update behavior is desired.
- `at(k)` throws `std::out_of_range` if the key is missing, whereas `find(k)` returns `end()`.
- `operator[](k)` on `std::unordered_map` can **insert a default value** when the key is not present; do not use it merely to test existence if you do not want to modify the table.
- `reserve` and `rehash` can **invalidate iterators**; separate guarantees for references/pointers to surviving elements must be distinguished from iterators.

Short comparison:

| Structure | Characteristics | Exact lookup |
| --- | --- | --- |
| `std::unordered_map` | Hash-based lookup; does not maintain sorted key order | `O(1)` average, worst case can be `O(n)` |
| `std::map` | Maintains key order with an ordered structure | `O(log n)` |
| Sorted array of records | Indexed access; binary search by key | `O(log n)`, positional updates can be `O(n)` |

## 12. Design example: warehouse inventory and identifier lookup

A system needs to:

1. Look up stock by **product code** thousands of times per second.
2. Update product quantity by code.
3. Occasionally export a report in **ascending code order**.

A Hash Map is a strong candidate for the first two needs, because key-based lookup/update can be efficient under good distribution. However, a hash table **does not automatically maintain ascending key order**. To produce an ordered report, you can:

- Extract pairs from the map and sort by code, typically `O(n log n)` key comparisons.
- Or use an ordered structure such as a balanced search tree if range queries and ordered reports happen frequently.
- Or maintain **a secondary ordered index**, accepting additional update synchronization and memory overhead.

### 12.1. Cases where you should not pick a Hash Map just for `O(1)`

If a table has only a few elements and only one query, a simple linear scan can be cheaper than building and maintaining a hash table. If you need to find "the smallest key greater than `x`" or all keys in range `[a,b]`, an ordered structure usually expresses the requirement more directly.

If keys lie in a small, fixed, **dense** integer domain, a direct-access array indexed by ID (or a bitset for membership) can skip hashing and collision handling, at the cost of memory proportional to the entire domain. If the domain is huge but only a few keys are present, a hash table can save memory compared to a full-domain indexed array.

### 12.2. Safety when handling untrusted data

If clients can control incoming keys, an overly simple hash can be exploited to produce many intentional collisions, driving up per-request cost sharply. Real implementations may use bit mixing, randomized seeds, or collision-defense techniques depending on the environment.

No strategy replaces input size limits, latency monitoring, and resource protection. When worst-case performance is a hard requirement, consider structures with appropriate guarantees or complementary architecture rather than assuming every hash table is fast in every case.

## 13. Common mistakes and self-checks

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Equating hash code with exact key position | Returns wrong record on collision | Use bucket/slot mapping step and equality check |
| Assuming equal hashes mean equal keys | Merges two distinct keys into one | Treat hash as locating signal, not proof of equality |
| Using a poorly distributed hash on patterned keys | Crowded buckets or long probe chains | Design/test hash distribution and collision strategy |
| Inserting duplicate key without checking | Breaks one-key–one-value invariant | Search for existing key then update value |
| Setting deleted open-addressing slot straight to EMPTY | Can break search path to another key | Use tombstones or proper shifting/rehash rules |
| Not rehashing after increasing bucket count | Old keys sit at wrong positions under new formula | Redistribute all entries when locating model changes |
| Claiming "hash table is always `O(1)`" | Ignores collisions, high load, and rehashing | State expectedness, assumptions, and worst case |
| Using `index = hash % m` with `m=0` | Invalid modulo operation | Always ensure positive bucket/slot count |
| Forgetting negative hashes or modulo differences across languages | Produces negative or out-of-bounds index | Normalize index to `[0,m)`, per language rules |
| Mutating fields affecting hash/equality while key is stored | Subsequent lookups fail or misbehave | Use immutable keys; change keys via delete/insert |
| Assuming hash map iteration order is key order | Report output is unstable or unsorted | Sort results or use an ordered map |
| Keeping iterators across rehash without checking contract | May use invalidated iterator | Re-acquire iterator by key after updates |
| Measuring `O(1)` while ignoring long-string hash cost | Underestimates time | Account for key size and comparison cost |
| Unsynchronized check-then-insert across threads | May duplicate updates or lose data | Use appropriate sync/locks/transactions API |

### 13.1. Invariant checklist when implementing a hash table yourself

After each operation, you can verify:

1. `size` equals the exact number of **distinct** keys currently stored, not the number of non-empty slots in chaining.
2. Every stored entry can be found again via `get(key)` and returns the right value.
3. Two equal keys cannot exist as two separate logical records.
4. If using chaining, entries must belong to the bucket given by current `index(key)`.
5. If using open addressing, the probe sequence from the starting slot must lead to the entry without being blocked by an improperly handled EMPTY slot.
6. After rehashing, all key–value pairs are preserved and entries are relocated properly.
7. Deleting a key does not break the ability to find other colliding keys.

A strong way to test an educational implementation is to generate many random operation sequences and compare state against standard `dict`, though this STEP 4 only builds **theoretical content and examples**, without running the lesson's subject-matter verification pass.

## 14. Practice exercises

**Exercise 1 — Mapping and collisions.** With `m=7`, `H(k)=k`, compute the buckets of keys `10,17,24,5,31`. Which keys collide? Why do equal hashes/buckets not mean the same key?

**Exercise 2 — Scanning in chaining.** A table has bucket `3` containing pairs `(10,"A"), (17,"B"), (24,"C")`. Describe the comparisons made during `get(24)`, `get(31)`, and `put(17,"B2")`. How does the table size change after the update?

**Exercise 3 — Linear probing.** Given a table with `m=7` slots, all empty. Insert `10,17,24,5` in order with `probe(k,t)=(k+t) mod 7`. Write down the actual positions and the sequence of slots checked when looking up `24`.

**Exercise 4 — Proper deletion.** Continuing Exercise 3, delete key `17` at slot `4`. Why could marking slot `4` as EMPTY make finding `24` fail? Describe the role of tombstones.

**Exercise 5 — Load factor.** With `n=18` keys and `m=12` buckets under chaining, compute `α`. Is that value valid? If switching to open addressing with 12 slots, is storing all 18 keys simultaneously feasible?

**Exercise 6 — Rehashing.** When changing from 7 to 13 buckets, what are the new initial positions of keys `10,17,24,5`? Can we just change `m` and leave entries in the old buckets?

**Exercise 7 — Equality and hashing.** Two keys `a` and `b` are considered equal by ID, yet the hash function also uses a mutable display name. What can go wrong? Propose a suitable hash/equality rule.

**Exercise 8 — Cost analysis.** Why can `get` in a hash table be `O(1)` expected yet `O(n)` worst case? Why can a single `put` cause `O(n)` work even without severe collisions?

**Exercise 9 — Choosing a structure.** Choose among an unsorted array, sorted array, hash table, and balanced tree for: (a) frequent exact SKU lookups; (b) frequent SKU traversal in range `[a,b]`; (c) a single lookup among three records; (d) integer IDs in domain `0..999` with most IDs present. Explain.

**Exercise 10 — Testing.** Propose at least six test cases for a custom hash map, covering duplicate keys, colliding keys, deletion, and rehashing; state expectations for `size` and finding remaining keys.

<details>
<summary>Answer hints</summary>

1. `10,17,24,31` all go to bucket `3`; `5` goes to bucket `5`. Hash/index only tells where to start searching, not that keys have equal values.
2. `get(24)` checks keys `10`, `17`, then `24`; `get(31)` checks all three pairs and concludes absent. `put(17,"B2")` finds key `17` and replaces the value without increasing `size`.
3. `10→3`, `17→4`, `24→5`, `5→6`. Lookup `24` checks slots `3,4,5` and stops upon seeing key `24`.
4. If slot `4` becomes EMPTY, searching from slot `3` can stop at `4`, never reaching `24` at `5`. A tombstone indicates this slot was once used, so probing must continue.
5. `α=18/12=1.5`. Chaining allows multiple entries per bucket, so it is valid. Open addressing with at most one entry per slot cannot store 18 entries in 12 slots simultaneously; it must expand or change design.
6. `10→10`, `17→4`, `24→11`, `5→5`. We cannot just change `m`: lookups under the new modulo will go to different buckets; entries must be redistributed.
7. Two equal keys with different hashes can end up in different buckets and be treated as two entries, or not be found after a change. Hash must depend only on fields participating in equality, kept stable while the key is in the table.
8. Collisions can make a bucket `Θ(n)` long or force probes to scan many slots. `put` can trigger a rehash, redistributing `n` records; constant cost is only expected/amortized under suitable assumptions.
9. (a) Hash table for frequent exact key lookups; (b) balanced tree or sorted array if updates are rare; (c) direct scan over a small array can be simpler; (d) direct ID-indexed array or bitset if only presence is needed, because the domain is small and dense.
10. Examples: empty table; insert new key; insert same key a second time to update; insert many colliding keys; look up a colliding but absent key; delete a key in the middle of a collision chain; delete an absent key; insert enough to trigger rehash; look up all keys after rehash; negative integer keys if the API supports them. `size` changes only when adding or removing an actually present key; remaining keys must still return the right values.

</details>

## 15. Key takeaways

**A hash function turns a key into locating information, not into a unique, immutable storage address.** A hash table uses the hash code to pick a starting bucket or slot, then **handles collisions and compares keys** to guarantee fetching the right record. Different keys can share a hash; conversely, keys considered equal must have consistent hashes.

Performance comes from the coordination of the **hash function**, **collision resolution**, **load factor**, and **rehash policy**. Under suitable assumptions, lookup/update typically has `O(1)` expected time; however, worst-case time can be `O(n)` and a single expansion can reorganize the entire table. When choosing among hash tables, arrays, trees, or bitsets, weigh exact-key lookup needs, ordering, updates, key cost, memory, and performance guarantees.
