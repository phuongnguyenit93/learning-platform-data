# Distinguishing a Key's Hash Code from a Table's Bucket Index

When using a **hash table**, we often hear the phrase "take the key's hash to find the slot holding the data". That phrasing is helpful for intuition, yet imprecise: a **hash code** is not necessarily a **bucket index**, and the initial bucket index is not necessarily the element's **final physical location**.

For example, the key `"a"` might be converted by an illustrative hash function into the number `97`. With a table of `8` buckets, the index is computed as `97 % 8 = 1`. If the table expands to `16` buckets, the index is `97 % 16 = 1`. For the key `"i"` with hash code `105`, the initial index is also `105 % 8 = 1`, but after expansion it becomes `105 % 16 = 9`. **The hash code does not change in this example; the index depends on table capacity.**

This is a foundational distinction of the **Hash Tables** chapter in the data structures course. It connects directly to key invariants, collisions, rehashing on expansion, expected access time, and choosing hash tables versus arrays, trees, or other data structures.

After this lesson, you will be able to:

- Identify the **key**, **hash code**, **bucket index**, and **actual storage location** at each step of a lookup.
- Compute an index from a hash code using modulo or bit masking in the appropriate model.
- Distinguish **two keys having the same hash code** from **two different hash codes mapping to the same bucket**.
- Explain why **key equality** must be checked, rather than comparing only hash codes or bucket indices.
- Describe what happens to indices when the table increases capacity and why elements must be redistributed.
- Write a small hash table using **separate chaining** and analyze the example's limitations.
- Evaluate hash computation cost, collision-handling cost, memory, load factor, and conditions for operations to achieve expected O(1) time.

## 1. Four concepts along a key's path

To avoid confusion, separate each layer:

| Concept | Suggested notation | Role |
|---|---|---|
| **Key** | `k` | Identifying data, such as `"user:42"` or a student ID. |
| **Hash code** | `h(k)` | Integer or bit string computed from the key by a hash function. |
| **Initial bucket index** | `i = c(h(k), m)` | Maps the hash code into a range of `m` buckets, usually `0..m-1`. |
| **Actual storage location / entry** | Depends on collision handling | An entry in a bucket's chain or a slot along a probe path. |

We often visualize the following flow:

```mermaid
flowchart LR
    K["Key k"] --> H["Hash function h(k)"]
    H --> C["Map by capacity m"]
    C --> B["Initial bucket index i"]
    B --> R["Handle collision / compare key"]
    R --> V["Entry holding key and value"]
```

Arithmetic example:

```text
key k = "a"
       |
       v
illustrative hash: h("a") = 97
       |
       v
bucket index, m = 8: 97 % 8 = 1
       |
       v
bucket[1] holds or leads to one or more (key, value) entries
       |
       v
compare actual key to find the exact "a"
```

**A hash function does not by itself pick a "permanent slot" for a key.** It produces an intermediate code. How the table turns that code into a location depends on bucket count, bit-mixing policy, collision handling, and sometimes table state.

### A bucket index differs from a regular array element index

In an array, `a[5]` directly accesses logical slot 5 because the caller **already has the index**. In a hash table, the caller supplies a **key**, and the system computes a hash code to decide where to look. The string key `"a"` is not index 97, nor does 97 mean the table must allocate at least 98 slots.

For a **direct-address table** with small integer keys in `0..m-1`, one can directly use `table[key]`. That is a specialized design, **not** the general rule for hash tables handling key spaces larger than the number of storage slots.

## 2. What is a hash code and what must it guarantee?

A hash function `h` maps keys to a code domain, typically fixed-width integers in implementations:

\[
h: K \rightarrow H
\]

Here `K` may contain infinitely many strings or objects, while `H` is the domain of hash codes used by the implementation. A hash function suitable for a hash table must satisfy key requirements:

1. **Consistent while the key is stored:** the same key with unchanged state must produce the same hash code under the table's rules.
2. **Compatible with equality comparison:** if two keys are considered equal, they must have the same hash code.
3. **Good enough distribution on expected keys:** avoid having many common keys or attacker-chosen keys fall into only a few buckets.
4. **Reasonable computation cost:** computing a key's hash code must be fast enough relative to lookup gains.

**Mandatory invariant:**

\[
a = b \Longrightarrow h(a) = h(b).
\]

The converse **does not hold**:

\[
h(a)=h(b) \centernot\Longrightarrow a=b.
\]

Two different keys can completely share a hash code, especially because there can be far more keys than finite hash values. A hash table therefore needs **actual key comparison** when searching for an entry, instead of trusting the hash code as a unique identifier.

### Illustrative hash functions vs. production hash functions

A very simple function for teaching is the sum of Unicode code points of characters:

```python
def simple_checksum(key: str) -> int:
    return sum(ord(ch) for ch in key)


assert simple_checksum("ab") == 195
assert simple_checksum("ba") == 195
assert "ab" != "ba"
```

`"ab"` and `"ba"` have the same code because addition does not depend on order. **This is a hash collision**, and this function has weak distribution; **do not use it in a real hash table**.

Hash functions used in runtimes usually combine values and positions in more complex ways, potentially mixing bits or using random seeds. Even so, **a good function does not eliminate collisions completely**; it only strives to make distribution and resistance to exploitation match system requirements.

## 3. Mapping a hash code to a bucket index

Suppose the table has `m > 0` buckets numbered `0` through `m-1`. A simple way to map is:

\[
i = h(k) \bmod m.
\]

In this formula, we assume `h(k)` has been normalized or modulo yields a result in `0..m-1`. **Python** handles `h % m` with `m > 0` to produce a non-negative result; in other languages, remainder on negative numbers can yield negative values, so appropriate normalization is required.

Examples:

| Key | Illustrative hash `h(k)` | Bucket count `m` | Index `h(k) % m` |
|---|---:|---:|---:|
| `"a"` | 97 | 8 | 1 |
| `"i"` | 105 | 8 | 1 |
| `"a"` | 97 | 16 | 1 |
| `"i"` | 105 | 16 | 9 |
| `"z"` | 122 | 8 | 2 |
| `"z"` | 122 | 16 | 10 |

Here `ord` codes of single ASCII characters are used for easy calculation, **not the result of `hash("a")` in Python**.

Three important observations:

- **Two different codes can share an index:** `97 != 105`, yet `97 % 8 = 105 % 8 = 1`.
- **One hash code can change buckets when `m` changes:** for code `105`, the index goes from 1 to 9 when `m` goes from 8 to 16.
- **An index cannot exceed the table range:** an 8-bucket table only has slots `0..7`, no matter how large the hash code is.

### When m is a power of 2

With a **non-negative** hash code and `m = 2^p`, we can compute:

\[
i=h(k)\ \&\ (m-1).
\]

This is a **bitwise AND**, equivalent to taking the low `p` bits of the hash code. For example, `97 & 7 = 1` and `105 & 7 = 1`.

Bitwise AND can be cheap, but creates a problem if **the low bits of the hash are poorly distributed**. For instance, if all hash codes in the data are multiples of 8 and the table has 8 buckets, every key lands in bucket 0. A real hash table may **mix the bits of the hash code before taking the index** or choose a different mapping policy.

**Do not conclude that every hash table uses `hash % capacity` or `hash & (capacity-1)`.** The formula is a common teaching model; real implementations may combine mixing functions, multiplication, probing, and other techniques.

## 4. Two distinct levels of collision

There are two phenomena that easily get lumped together under "collision".

### 4.1. Hash collision

Two different keys produce **the exact same hash code**:

\[
k_1\neq k_2,\quad h(k_1)=h(k_2).
\]

Example with `simple_checksum`:

```text
"ab" --> h = 195
"ba" --> h = 195
```

Whether the table has 8, 16, or 1024 buckets, if position selection relies solely on **that hash code**, the two keys have the same input to the bucket-mapping step.

### 4.2. Bucket collision

Two keys have different hash codes yet **the same index after compression**:

\[
h(k_1)\neq h(k_2),\quad c(h(k_1),m)=c(h(k_2),m).
\]

Example:

```text
h("a") = 97  --\
                +--> index = 1 when m = 8
h("i") = 105 --/
```

Here there is **no hash collision**, yet there **is a bucket collision**.

If two keys have the same hash code, they also share the same initial bucket under a mapping function that depends only on hash code and capacity. However, two keys sharing a bucket **do not necessarily** share a hash code.

| Situation | Are hash codes equal? | Are initial buckets equal? |
|---|---|---|
| `"ab"` and `"ba"` with sum-of-`ord` function | **Yes** | Yes, under the same hash-mapping function. |
| `"a"` and `"i"` with codes 97, 105, 8-bucket table | **No** | **Yes**, both in bucket 1. |
| `"a"` and `"i"` with codes 97, 105, 16-bucket table | No | No, 1 and 9 respectively. |

**Key point:** at either level, the table must never take the hash code or bucket index as sufficient proof that **two keys are equal**.

## 5. What is a bucket and where is the "actual slot"?

The notion of a bucket also depends on the **collision-resolution** method.

### Separate chaining: a bucket holds multiple entries

With **separate chaining**, each bucket keeps a list or structure of `(key, value)` entries. When two keys map to the same bucket, they can coexist:

```text
8-bucket array:

index   contents
  0     []
  1     [("a", 10)] -> [("i", 20)]
  2     []
  3     []
  4     []
  5     []
  6     []
  7     []
```

To find `"i"`, the table computes the hash code and then bucket 1, then **scans the bucket's entries and checks keys**. The bucket index is the location of the **chain of candidates**, not a unique identifier for one entry.

A bucket can hold 0, 1, or many elements; the bucket count `m` does not force the maximum entry count to be `m`.

### Open addressing: the first index may not be the final slot

With **open addressing**, `(key, value)` pairs live directly in the slot array. If the slot at the initial index already holds another key, the algorithm **probes other slots** along a sequence of positions.

Example of **linear probing** on an 8-slot table:

```text
h("a") = 97  => 97 % 8 = 1
h("i") = 105 => 105 % 8 = 1

Slot 1: ("a", 10)
Slot 2: ("i", 20)  <-- "i" must probe past slot 1 to be stored at slot 2
```

Thus, for key `"i"`:

- **Hash code:** 105 in the illustrative model.
- **Initial index:** 1.
- **Physical slot holding the element:** 2.

When looking up `"i"`, the table must follow the **same probing rule**, compare keys encountered, and stop according to the algorithm's termination condition.

When deleting an element in an open-addressing table, one cannot arbitrarily leave an "unused empty" slot in the middle of a probe path: that could make lookups terminate too early. Many implementations use **tombstones** or an appropriate shifting algorithm.

**Important distinction:** a "bucket index" may be the index of a candidate list in chaining, or the **starting point of a probe sequence** in open addressing. Do not equate it with the final storage position.

## 6. Lookup and update workflow: keys must be compared

A `get(key)` operation in a chained table typically has these steps:

1. **Compute hash code** `h(key)`.
2. **Compute bucket index** `i = c(h(key), m)`.
3. **Fetch the chain of entries at bucket `i`**.
4. **Compare the key** of each entry with the target key.
5. Return the value when an entry with an equal key is found; if the chain ends, report not found.

```text
get("i")
   |
   v
h("i") = 105
   |
   v
105 % 8 = 1
   |
   v
bucket[1] = [("a", 10), ("i", 20)]
   |                |
   | "a" != "i"    | "i" == "i"
   v                v
skip             return 20
```

If it simply returned **the first entry in bucket 1**, `get("i")` could wrongly return `"a"`'s value. That is why **key comparison** is a mandatory part of a hash table.

When `put(key, value)` encounters a bucket that already has an entry with the same key, it must **update the value** instead of automatically adding a second record (for a map specification: each key appears once). If the key differs yet shares the bucket, both must be stored using the chosen collision method.

**A hash can help filter candidates**, but cannot completely replace equality checks. Some implementations cache the hash inside each entry to quickly skip entries that definitely have a different hash, and still check equality when hashes match.

## 7. Python illustration: a hash table using chaining

Below is an **educational** implementation for `str` keys and integer values. It clearly separates:

- `_hash_code(key)` producing a **non-negative 64-bit hash code**.
- `bucket_index(key)` mapping the hash code by the **current bucket count**.
- `_buckets` array storing `(key, value)` chains.
- When load factor exceeds the threshold, the table **doubles the bucket count and redistributes entries**.

The hash function uses multiplication and 64-bit masking to keep the example simple. **Do not use it for cryptographic purposes, handling adversarial keys, or replacing production `dict`**; this is purely an illustrative function that can produce collisions and offers no attack resistance.

```python
class TeachingHashMap:
    def __init__(self, capacity: int = 8) -> None:
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets: list[list[tuple[str, int]]] = [
            [] for _ in range(capacity)
        ]
        self._size = 0

    @staticmethod
    def _hash_code(key: str) -> int:
        # Illustrative hash code, kept in 0..2**64-1.
        h = 0
        mask = (1 << 64) - 1
        for ch in key:
            h = (h * 31 + ord(ch)) & mask
        return h

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    def __len__(self) -> int:
        return self._size

    def bucket_index(self, key: str) -> int:
        return self._hash_code(key) % self.capacity

    def _grow(self) -> None:
        old = self._buckets
        self._buckets = [[] for _ in range(2 * len(old))]

        # Each key is placed into a bucket under the NEW capacity.
        for bucket in old:
            for key, value in bucket:
                index = self.bucket_index(key)
                self._buckets[index].append((key, value))

        # _size is unchanged because no logical keys are added or removed.

    def put(self, key: str, value: int) -> None:
        index = self.bucket_index(key)
        bucket = self._buckets[index]

        # Update if key already exists: do not increment size.
        for pos, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[pos] = (key, value)
                return

        # Only expand when about to insert a genuinely new key.
        if (self._size + 1) * 4 > self.capacity * 3:
            self._grow()
            index = self.bucket_index(key)
            bucket = self._buckets[index]

        bucket.append((key, value))
        self._size += 1

    def get(self, key: str) -> int:
        bucket = self._buckets[self.bucket_index(key)]
        for stored_key, value in bucket:
            if stored_key == key:
                return value
        raise KeyError(key)

    def remove(self, key: str) -> int:
        bucket = self._buckets[self.bucket_index(key)]
        for pos, (stored_key, value) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(pos)
                self._size -= 1
                return value
        raise KeyError(key)


table = TeachingHashMap(capacity=8)

# For single ASCII character keys, _hash_code returns exact ord.
assert table._hash_code("a") == 97
assert table._hash_code("i") == 105
assert table.bucket_index("a") == 1
assert table.bucket_index("i") == 1

table.put("a", 10)
table.put("i", 20)
assert table.get("a") == 10
assert table.get("i") == 20

table.put("i", 21)  # Update, do not insert duplicate key.
assert len(table) == 2
assert table.get("i") == 21

# Insert enough new keys to trigger increasing bucket count.
for offset, key in enumerate(("b", "c", "d", "e", "f")):
    table.put(key, 100 + offset)

assert table.capacity == 16
assert table.bucket_index("a") == 1
assert table.bucket_index("i") == 9
assert table.get("a") == 10
assert table.get("i") == 21

assert table.remove("a") == 10
assert len(table) == 6
```

### Why must entries be redistributed after expansion?

Before increasing capacity:

```text
m = 8
h("a") = 97  => bucket 1
h("i") = 105 => bucket 1
```

After increasing capacity:

```text
m = 16
h("a") = 97  => bucket 1
h("i") = 105 => bucket 9
```

If we only changed `capacity` from 8 to 16 while **leaving entries in their old buckets**, `get("i")` would look in bucket 9 while `"i"` was still sitting in bucket 1, yielding a wrong result. Therefore, **increasing bucket count must be accompanied by redistribution** or a special organization mechanism guaranteeing consistent lookup.

**A key's hash code does not necessarily change during expansion.** Normally, the table recomputes the **index** using the new capacity; an implementation may store the old hash code in each entry to avoid recomputing it over the entire key.

### Limitations of the example

- `TeachingHashMap` uses **chaining** and an array of Python lists, which does not reflect the exact memory layout of `dict`.
- The illustrative `_hash_code` computes over **Python string code points**, not the standard Unicode/bytes hashing policy of another system.
- Each hash calculation for a key of length `L` takes O(L) operations; this example does not cache hashes inside entries.
- Removing from a bucket with many entries may require shifting elements in the bucket's Python list; for a bucket of length `b`, `list.pop(pos)` also costs O(b).
- There is no shrinking mechanism, resource limits, or thread safety. Those parts must be designed separately if taken to production.

## 8. Equal hash codes do not mean equal keys

A map-style table maintains the invariant: **each logical key maps to only one value**. To enforce that, a consistent **equality** relation is needed, not just a hash code.

For a pair of keys `a` and `b`, the mandatory property of standard hashing APIs is:

\[
a == b \Longrightarrow hash(a) == hash(b).
\]

If `a != b`, they **can** have the same hash and must be handled as two distinct keys.

In Python, user-defined classes overriding `__eq__` and `__hash__` must obey this rule. An object whose hash-contributing fields can still be mutated after insertion into a table introduces risk: after mutation, its hash code can change and lookups using the new hash will go to a different bucket/probe path.

Example of an immutable key:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class StudentKey:
    school: str
    student_id: int


k1 = StudentKey("A", 42)
k2 = StudentKey("A", 42)
k3 = StudentKey("B", 42)

assert k1 == k2
assert hash(k1) == hash(k2)
assert k1 != k3

students = {k1: "Enrolled"}
assert students[k2] == "Enrolled"
```

There is no requirement that `hash(k1) != hash(k3)`: they can share a hash code and the dictionary must still distinguish them via key comparison.

### Why are mutable keys dangerous?

Suppose a `UserKey`'s hash code depends on `user_id`. If an object is being used as a key in a table and then `user_id` is modified, `hash(key)` can change to a different value. On lookup, the table uses the new hash and does not reach the original storage region; lookup or deletion operations can behave unexpectedly.

Common solutions are:

- Use **immutable** keys or hash only attributes that do not change while the key resides in the table.
- If an identifying attribute must change, **remove the old key and insert the new key** following the data contract.
- Keep `__eq__` and `__hash__` consistent within the same execution session.

Note: a key having an immutable type **does not by itself guarantee good hash distribution**; it only helps preserve identity invariants.

## 9. Complexity: must include hash creation and bucket search

The statement "hash table lookup is O(1)" is only accurate when stating the **distribution assumption**, **key length**, and **collision resolution**.

Let:

- `n`: number of entries currently in the table.
- `m`: number of buckets/slots currently allocated by the table.
- `L`: length of the key fed to the hash function (in bytes/code units/code points scanned by the function).
- `\alpha=n/m`: **load factor** in the standard chaining model.

With chaining and assuming keys are spread fairly evenly:

1. **Computing the hash:** typically O(L) if the entire key of length `L` must be read.
2. **Computing the index:** O(1) once the hash code is obtained.
3. **Searching the bucket:** expected bucket length depends on `\alpha`; with suitable distribution, O(1 + `\alpha`) entry inspections.
4. **Comparing keys:** may need to inspect key contents; not every string comparison is O(1).

When keeping `\alpha` bounded by a constant and assuming a well-distributed hash code, lookup is commonly described as **O(1) expected** in the number of entries, **if key hash/equality cost is treated as O(1)**. For long string keys, one must add the cost of reading the key and actual comparisons.

| Operation / case | Commonly stated cost | Conditions and caveats |
|---|---|---|
| Compute index from an existing hash code | **O(1)** | One modulo/mask or fixed-size bit mixing. |
| Compute hash of a string of length L | **O(L)** | If the function must scan all L units of the key. |
| Lookup/insert/delete in a hash table | **O(1) expected** | Well-distributed function, load control, basic hash/equality treated as O(1). |
| Lookup when all keys share one bucket | **O(n)** | Heavy collisions, requiring linear scan of the chain. |
| Expand and redistribute n keys | Typically **O(n)** if key hashing is O(1) | Can cost additional total key length if strings must be rehashed. |
| Insertions across multiple geometric expansions | **O(1) amortized** for redistribution cost per entry | Assumes capacity grows by a constant factor and suitable distribution. |
| Memory of chained table | **O(n + m)** | Has n entries and m buckets; plus object/metadata overhead per implementation. |

**Distinguishing "expected" and "amortized":**

- **O(1) expected** lookup is usually based on a **hash distribution model** so that the number of elements per bucket stays small.
- **O(1) amortized** table growth is based on **the total cost of expansions** over a sequence of operations.

These two claims have different justifications. A table can expand infrequently yet still have slow lookups if the hash is poor; or a hash can distribute well while an expansion policy incurs unreasonable copying costs.

### When the load factor grows

If `n` grows while `m` stays fixed, `\alpha=n/m` grows. With chaining, the average number of entries per bucket also rises, making lookups and updates costlier. Increasing `m` spreads entries across more buckets, trading extra memory and redistribution effort.

With **open addressing**, the slots capable of holding entries face a different constraint than chaining (multiple independent entries cannot share one slot). Too high a load factor makes probe sequences long; a load threshold appropriate for the probing and deletion policy must be maintained.

## 10. Bit distribution and choosing the mapping function

Suppose a table has `m=8` and picks the index via `h & 7`. If the hash codes of a key set are:

```text
8, 16, 24, 32, 40, ...
```

then **the low three bits are always 0**. Every key falls into bucket 0, even though the hash codes are **different**.

```text
h         h & 7
8           0
16          0
24          0
32          0
40          0
```

This example shows that **hash code dispersion must be evaluated together with the index-compression method**. A hash function whose distinguishing information sits in high bits can perform poorly if the table takes only low bits without mixing.

Several mapping techniques can be used:

- **Modulo:** `index = h % m`, with `m > 0` and negative-number normalization when needed.
- **Bit mask:** `index = h & (m-1)` when `m` is a power of 2, assuming the low bits are reasonably distributed.
- **Bit mixing before indexing:** combining high/low bits or using multiply/rotate/shift operations to improve distribution in the index range.
- **Seeded hash functions:** varying randomization per run to reduce predictability of deliberate collisions.

No choice automatically guarantees collision immunity for **every key set**. In environments accepting keys from untrusted users, pay attention to **collision-flooding attacks** that degrade performance. Hashes for data tables and **cryptographic** hashes have different goals; do not assume an ordinary hash code is secure against an adversary.

## 11. Changing the bucket count: hash code, index, and rehashing

Suppose a table expands from `m=8` to `m=16` buckets upon reaching a load threshold. We keep the same function `h` and the same keys:

```text
Old table: m = 8
------------------------
"a": h=97  -> bucket 1
"i": h=105 -> bucket 1
"z": h=122 -> bucket 2

New table: m = 16
------------------------
"a": h=97  -> bucket 1
"i": h=105 -> bucket 9
"z": h=122 -> bucket 10
```

**Rehashing** in the context of growing a table usually means **redistributing entries according to the new layout**. The term does not necessarily mean **changing each key's hash code value**: the table can keep or recompute the same hash code and then compute the index based on the new `m`.

An open-addressing design must also rebuild the probe paths for the new table size; old physical positions must not be treated as fixed indices.

### Why not store an "old index" in an object as a durable identifier?

- The index depends on capacity and the table's compression policy.
- The index can change when the table grows/shrinks, or after deletion and shifting in open addressing.
- One index can be shared by multiple keys (chaining) or merely be a probe starting point (open addressing).
- A different table, a different run, or a different hash function can use a completely different layout.

Therefore, if you need a **persistent ID** for an object, use a dedicated application ID (an identifying number, UUID, data key, ...), **not a bucket index** or a runtime `hash()` value as an ID.

## 12. Python `hash()` and `dict`: what can and cannot be inferred?

Python provides `hash(key)` for hashable objects and `dict` to map keys to values. However, **you cannot deduce a `dict`'s actual slot via `hash(key) % len(dict)`**:

- `len(dict)` is **the number of entries**, not the number of allocated physical buckets.
- `dict` has its own collision handling, slot layout, and optimizations; it is **not** the chained array in our example.
- `hash()` values can be negative; **a hash code is not an array index**.
- Certain types, notably strings and bytes in common Python configurations, use randomization/salting so hashes **can differ between runs**. Do not use `hash()` to create long-lived IDs or stable cross-process checksums.
- A `hash(key)` call is not guaranteed to be O(1) for every key type. If all data must be read to produce the code, hashing cost can depend on length; some objects/runtimes cache the code for reuse.

Semantically safe example:

```python
m = {"a": 10, "i": 20}

assert m["a"] == 10
assert m["i"] == 20
assert len(m) == 2

# Only illustrates that hash is a code, not a physical slot.
code = hash("a")
index_in_demo = code % 8
assert 0 <= index_in_demo < 8

# There is no guarantee that "a" sits at slot index_in_demo in dict!
```

Another scenario: two objects of a custom class considered **equal** by `__eq__` must have compatible `__hash__`. Otherwise, the table may fail to retrieve keys properly even though the user considers them "equal".

**Interact with a hash table through its abstract interface, not by relying on internal runtime slot positions.** Slot placement details can change across library versions, platforms, insertion/deletion history, or allocation strategies.

## 13. When should you consider another structure?

A hash table is usually appropriate when you need **key-based lookup, update, and deletion** with good expected performance. However, there are needs where another structure is simpler or offers stronger guarantees:

| Need | Structure to consider | Reason |
|---|---|---|
| Small, contiguous integer keys with known bounds | Array / direct-address table | Can index directly without hashing. |
| General key-based lookup, no sorted order needed | Hash table | Usually O(1) expected with suitable hash and load. |
| Iterating keys in order or range queries | Balanced search tree | Supports O(log n) lookup/update and ordered traversal. |
| Fetching the highest-priority element | Heap / priority queue | Invariant by priority, not by bucket index. |
| Traversing in FIFO order | Queue / deque | Guarantees arrival order, not hash order. |
| Only sequential scanning at small scale | Simple array or list | Hashing and bucket allocation overhead may not pay off. |
| Frequent string prefix lookups | Trie or prefix index | Organized by character/code unit rather than whole-key hash code. |

The takeaway from this topic is not "hash is always faster", but **how mapping keys to locations carries its own invariants and trade-offs**. If ordering, key size, input distribution, or worst-case bounds matter, choose a structure based on the entire workload rather than a single O(1) label.

## 14. Common misconceptions

1. **"The hash code is the bucket index."** False: the hash code usually needs to be mapped by the bucket count.
2. **"A key's hash must lie in `0..m-1`."** No: a hash can be a large or signed integer, while the index is bounded by capacity.
3. **"Two keys sharing a bucket means their hashes are equal."** Not necessarily: `97` and `105` both go to bucket 1 when `m=8`.
4. **"Two keys with equal hashes means they are the same key."** No: `"ab"` and `"ba"` can collide under a character-code-sum function.
5. **"A bucket always holds exactly one value."** False for chaining; a bucket can hold many entries.
6. **"The initial index is the final physical location."** Not necessarily true for open addressing when probing occurs.
7. **"Growing capacity only requires changing m."** No: layout must be updated so lookups under the new index find the right entry.
8. **"The same key always has the same hash across all runs."** Not guaranteed when a runtime uses randomization or hash rules change; it only needs to be consistent per contract while the table is in use.
9. **"Different hashes mean keys can never meet in the table."** They can still compress into the same bucket.
10. **"A good hash means collisions never happen."** Collisions cannot be eliminated completely when possible keys exceed the hash/bucket domain.
11. **"Hash table lookup is always O(1) even for very long strings."** You must account for reading/hashing/comparing the key.
12. **"`len(dict)` gives the bucket count."** It gives the count of key–value pairs, not physical capacity.
13. **"Hash codes can be used as permanently stored IDs."** Advisable not to, due to collisions and differences across runtime environments.
14. **"Comparing hashes alone is enough during lookup."** Key equality must be checked if hashes or buckets collide.
15. **"Mutating a key after insertion has no effect."** If hash/equality-contributing attributes change, lookup invariants can break.

## 15. Self-check exercises

**Question 1.** A hash function gives `h("alpha") = 214`. The table has `m=10` buckets and uses `i=h % m`. What is the hash code, and what is the bucket index? If `m` increases to 16, what is the new index?

**Question 2.** Two keys `k1` and `k2` have `h(k1)=42`, `h(k2)=50`. With an 8-bucket table, do they have a **hash** collision or a **bucket** collision? After growing to 16 buckets, what are the two indices?

**Question 3.** Two strings `"ab"` and `"ba"` share a hash code under the sum-of-`ord` function. Can we conclude they are the same key? What must a chained table do to tell them apart?

**Question 4.** In open addressing, `h(k)=25` and `m=8`. The initial index is 1, yet slot 1 already holds another key, while slot 2 is empty. With linear probing, where is the new entry stored? When looking it up again, where must the table start?

**Question 5.** A table has `m=8` and hash codes `8,16,24,32`. If `index=h & 7` is used, which buckets do the codes go into? Is the issue in the hash codes or the bit-mapping method (or their combination)?

**Question 6.** Why can changing `capacity=8` to `capacity=16` without redistributing entries cause `get("i")` to fail in the `h("i")=105` example?

**Question 7.** In Python, why can you not determine the storage slot of key `"a"` in a `dict` using `hash("a") % len(dict)`?

**Question 8.** If hashing a string of length `L` takes O(L), yet each bucket holds one entry on average, can one claim total lookup time is always O(1) in `L`? State the cost components.

**Question 9.** An object uses field `id` to compute `__hash__` and then has `id` modified while still in the table. Which invariant risks breaking, and what is a safer design?

**Question 10.** Briefly distinguish **O(1) expected for lookup** and **O(1) amortized for table expansion**. What assumption does each guarantee rest upon?

### Answer hints

1. The hash code is **214**. With `m=10`, index `214 % 10=4`. With `m=16`, index `214 % 16=6`. The hash code does not change in this problem; the index depends on `m`.
2. `42 != 50` so **no hash collision**, yet `42 % 8 = 50 % 8 = 2` so there is a bucket collision. When `m=16`, the indices are `10` and `2`, respectively.
3. **No**. Equal hash codes do not guarantee equal keys. The bucket must hold multiple entries and compare `stored_key == query_key` to find the right one.
4. The starting index is `25 % 8 = 1`; with linear probing, the entry can be placed at **slot 2**. When searching, the table must recompute the starting index 1 and probe by the same rule.
5. All four codes yield index **0** because their low three bits are 0. One must examine the hash distribution **together with** the policy of taking only the low three bits; this can be improved with bit mixing or another mapping function.
6. Before resizing, `105 % 8=1`. After resizing, `105 % 16=9`; if the entry stays in bucket 1 while lookup checks bucket 9, the result will be wrong. Entries must be redistributed.
7. `len(dict)` is **the number of entries**, not the number of buckets. Furthermore, `dict` has internal collision-handling and slot-placement algorithms that do not promise direct modulo like the example.
8. **No**. Computing the hash from the key can take O(L); additionally, getting the bucket is O(1), while scanning the bucket and comparing keys depend on entry count and string length. Expected O(1) usually assumes key hash/equality operations take constant time or are accounted for separately.
9. Changing `id` can change the key's hash, breaking hash/equality consistency and lookup capability. Use **immutable keys** or remove the old key and insert the new key consistently.
10. **Expected** O(1) relies on suitable hash distribution and keeping the load factor reasonable. **Amortized** O(1) for table expansion relies on the total cost of redistributions over a sequence of insertions when capacity grows by a constant factor; they are two different arguments.

## Key takeaway

**A hash code is not a bucket index in the table.** The hash code `h(key)` is the output of the hash function; the table uses a mapping depending on capacity and implementation policy to choose an **initial bucket**. If a collision occurs, **separate chaining** searches further within an entry chain while **open addressing** probes further slots — the actual physical position may differ from the initial index.

Two keys with **different hash codes** can still share a bucket; two keys with **the same hash code** are not necessarily equal. When **capacity changes**, indices can change even though hash codes stay the same, so the table must reorganize its data. For a complete performance analysis, add **key hashing cost**, **collision handling**, **equality comparison**, **load factor**, and **redistribution on expansion**, rather than treating a single remainder operation as the entire hash table.
