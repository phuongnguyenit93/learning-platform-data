# Hash Tables, Hash Functions, Collisions, and Key-Based Lookup

A student management system needs to return a profile given `student_id`. Storing profiles in a list and comparing IDs sequentially may require scanning all \(n\) records. However, with a **hash table** mapping student IDs to profiles, key lookup usually takes only a small number of operations, not growing linearly with record count when appropriate assumptions on the hash function and load factor hold.

That approach raises several questions: how does a string like `"SV1024"` lead to a storage location? What if two different keys map to the same location? Why is deletion not as simple as clearing one slot? When can performance degrade from nearly constant to linear? And why must two objects considered equal have compatible hash codes?

This lesson, **"Hash Tables, Hash Functions, Collisions, and Key-Based Lookup"**, belongs to the **Data Structures** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects information representation, computational thinking, logic, algorithms, and complexity analysis with real scenarios in applications, memory, networks, operating systems, and databases.

## 1. Learning Objectives

After completing this lesson, you can:

1. Explain the **key–value** model, hash tables, and the differences between key, hash code, slot index, and value.
2. Compute an illustrative hash function and trace insertion, lookup, update, and deletion in a finite table.
3. Explain why **collisions** are normal and do not mean data must be lost.
4. Distinguish the two major collision-handling families: **separate chaining** and **open addressing**.
5. Describe linear probing, clustering, deletion markers (tombstones), and lookup termination conditions.
6. Compute the **load factor** \(\alpha=n/m\), and understand how load factor affects cost and table resizing.
7. Properly interpret **expected**, **worst-case**, and **amortized** complexity, as well as the cost of long keys and hashing.
8. Use Python `dict`/`set` following hashable-key rules and consistency between `hash` and `==`.
9. Connect hash tables to caching, indexing, frequency counting, deduplication, and defending against adversarial inputs.
10. Design invariant tests, handle edge cases, and choose hash tables when appropriate.

## 2. From Sequential Search to Key-Based Lookup

### 2.1. The Mapping Problem

Suppose we have a list of students:

~~~python
students = [
    {"id": "SV01", "name": "An"},
    {"id": "SV07", "name": "Bình"},
    {"id": "SV12", "name": "Chi"},
]
~~~

Searching sequentially:

~~~python
def find_student_linear(records: list[dict], student_id: str):
    for record in records:
        if record["id"] == student_id:
            return record
    return None


print(find_student_linear(students, "SV07"))
# {"id": "SV07", "name": "Bình"}
~~~

If there are \(n\) records and each ID comparison is modeled as constant cost, worst-case lookup takes \(\Theta(n)\) comparisons. When the record sits at the front of the list, it can be found in a single comparison. If IDs are long strings, string comparison cost must also be considered.

A hash table reorganizes storage so a **key** quickly leads to a **candidate bucket/slot**. In Python:

~~~python
students_by_id = {
    "SV01": {"name": "An"},
    "SV07": {"name": "Bình"},
    "SV12": {"name": "Chi"},
}

print(students_by_id["SV07"])   # {"name": "Bình"}
~~~

We no longer write an application-level loop scanning the list. Still, that **does not mean** the computer performs lookup by magic or that every lookup takes one operation. The hash table must compute a hash code, locate a slot, handle collisions, and compare keys.

### 2.2. Four Components Not to Confuse

| Component | Role | Example |
|---|---|---|
| **Key** | Identity used to locate a record | `"SV07"` |
| **Value** | Data associated with the key | `{"name": "Bình"}` |
| **Hash code** | Integer computed from the key by a function | E.g., integer `5321` from an illustrative function |
| **Bucket/slot index** | Starting lookup location in a table of size \(m\) | E.g., \(5321\bmod11=8\) |

A hash code **is not the key**: two keys can produce the same hash code. A table index **is not the hash code**: it is usually derived from the hash code and table size, e.g., via modulo or another mapping. Values **do not necessarily participate in hashing** during key lookup.

### 2.3. Basic Operations and Contract

For a map/dictionary-style hash table, operations are typically:

- `put(key, value)`: if key is absent, insert the pair; if present, update the value for the **same key** per contract.
- `get(key)`: find the key's value; if absent, return a convention value or raise an error per API.
- `contains(key)`: check whether the key exists.
- `delete(key)`: remove the key–value pair and handle missing keys.
- `len(table)`: return the number of distinct keys currently stored.

Distinguish a **map/dictionary** from a **multimap**: a standard map holds **one current value per distinct key**; a multimap can associate multiple values with one key. Re-inserting an existing key into a map typically **does not increase** the item count.

## 3. Hash Functions: Turning a Key into a Hash Code

A **hash function** \(h\) maps a key from valid domain \(K\) into a hash code domain \(H\):

\[
h:K\rightarrow H.
\]

A hash function for a hash table aims to be fast to compute, **consistent for an unchanged key across storage and lookup**, and distribute common keys well enough to limit concentrated collisions.

A hash function is not **one-to-one** over a large key domain: it neither needs nor usually can assign distinct hash codes to every possible key.

### 3.1. Simple Example with Integer Keys

Use a table with \(m=7\) slots and index function:

\[
index(k)=k\bmod7.
\]

For integer keys:

| Key \(k\) | \(k\bmod7\) | Starting slot |
|---:|---:|---:|
| 10 | 3 | 3 |
| 17 | 3 | 3 |
| 24 | 3 | 3 |
| 5 | 5 | 5 |
| 12 | 5 | 5 |
| 20 | 6 | 6 |

Keys `10` and `17` differ yet map to slot `3`. This is a **collision**, not a calculation bug. When a table has only seven slots while the key space has infinitely many integers, the **pigeonhole principle** dictates that not all keys can map to distinct slots.

The `k % 7` model is strictly pedagogical. It clusters easily on patterned data, such as keys spaced by multiples of 7. Production hash functions require bit-mixing strategies or stronger functions alongside proper table sizing and key considerations.

### 3.2. How Might a String Hash Function Be Visualized?

A very simple illustration:

\[
h_{\text{sum}}(s)=\sum_{c\in s}code(c),
\]

followed by modulo \(m\). Under ASCII, `"AB"` and `"BA"` have the same character-code sum, so they **collide despite differing order**.

~~~python
def naive_hash_index(text: str, capacity: int) -> int:
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    return sum(ord(ch) for ch in text) % capacity


assert naive_hash_index("AB", 11) == naive_hash_index("BA", 11)
~~~

The takeaway is **not** to use this character-sum algorithm in production. Rather, it shows an easy-to-write function can distribute poorly. Practical hash functions incorporate both character **values and positions**, mix bits, and account for inputs crafted to induce collisions.

### 3.3. Hash Function Quality Depends on the Key Set

"Good distribution" does not mean every slot receives the exact same count in a finite sample. It usually means keys **expected in practice** do not pile heavily into a few slots under suitable models/assumptions.

If all keys have the form `7t+3`, `k % 7` sends every single one to slot 3. Even with plenty of empty slots, queries at slot 3 still have to process many keys.

A hash function good for one key distribution might perform poorly for another. Choice of hash function, index-mapping rule, collision resolution, and load limits must be evaluated **together**.

### 3.4. Hash Codes, Encryption, and Cryptographic Hashing Are Three Different Things

- **Hash tables** use hash codes to locate storage and lookup positions.
- **Encryption** uses cryptographic keys to protect confidentiality and normally has a decryption mechanism.
- **Cryptographic hashes** target security properties such as preimage resistance and collision resistance under threat models.

Do not treat a hash table's hash code as a security token, a unique ID, or reversible encryption. Hash tables must **keep the original key or sufficient information to match keys** to handle collisions and verify an actual match. Using a cryptographic hash function also does not automatically make a hash table immune to every attack or optimal in performance.

## 4. Collisions: Why Must Actual Keys Be Checked?

Suppose a table has only \(m\) slots and we insert \(n>m\) distinct keys. By the pigeonhole principle, **at least two keys must map to the same starting slot**. Even when \(n\le m\), collisions still arise from hash distribution.

### 4.1. Collision Does Not Mean Equal Keys

If:

\[
h(k_1)=h(k_2),
\]

we **cannot** conclude:

\[
k_1=k_2.
\]

For example, `10 % 7 = 17 % 7 = 3` yet `10 != 17`. Therefore a correct lookup algorithm must:

1. Compute the hash code / starting slot of the target key.
2. Inspect candidates in the relevant bucket or probe sequence.
3. Compare **stored keys** against the **requested key** using the key type's equality rule.
4. Return the value only after confirming the exact key; if the valid search region/chain ends, report absent.

Simply storing `value` at `h(key)%m` and overwriting any prior entry on collision **loses data** and violates the map contract.

### 4.2. Two Main Collision-Resolution Strategies

| Strategy | Idea | Characteristics |
|---|---|---|
| **Separate chaining** | Each bucket holds a collection/list of colliding key–value pairs | A single bucket can hold multiple items |
| **Open addressing** | All items reside in the table's own slots; collisions probe subsequent slots by a rule | Requires managing empty slots, deleted markers, and keeping load factor < 1 in standard designs |

Both must preserve correctness: find the right key, update without creating duplicate keys, delete without breaking lookups for other keys, and maintain accurate item counts.

### 4.3. Finite Table Model and Item Count

Let:

- \(m\): number of buckets/slots in the table, depending on strategy.
- \(n\): number of **distinct keys** currently stored.
- \(\alpha=n/m\): **load factor**.

With separate chaining, \(\alpha\) **can exceed 1** because each bucket holds multiple pairs.

With open addressing storing one pair per slot and no external overflow store, \(n\le m\) is required, and to retain empty slots for probing, \(\alpha<1\) is normally maintained. Both strategies share the formula \(\alpha\), yet **the same \(\alpha\) value does not yield identical performance** because lookup mechanics differ.

## 5. Collision Resolution via Separate Chaining

In this approach, the table has \(m\) buckets. Each bucket maintains a list or substructure holding all \((key,value)\) pairs sharing that starting index.

### 5.1. Step-by-Step Trace

Using \(m=7\) and \(index(k)=k\bmod7\), insert keys `10`, `17`, `24`, `31` sequentially.

~~~text
bucket 0: []
bucket 1: []
bucket 2: []
bucket 3: [(10,A), (17,B), (24,C), (31,D)]
bucket 4: []
bucket 5: []
bucket 6: []
~~~

Four distinct keys land in bucket 3. To look up key `24`:

1. Compute `24 % 7 = 3`.
2. Go to bucket 3.
3. Compare keys sequentially: `10 != 24`, `17 != 24`, `24 == 24`.
4. Return value `C`.

This storage **loses no data** on collision. Clearly, however, query cost depends on **chain length inside the bucket**, not solely total bucket count.

### 5.2. Insert, Lookup, Update, and Delete

Pseudocode for buckets storing lists of pairs:

~~~text
PUT(key, value):
    b = BUCKET(index(key))
    if b contains a pair with key equal to key:
        update that pair's value
        return
    append (key, value) to b
    size = size + 1

GET(key):
    b = BUCKET(index(key))
    for each (saved_key, value) in b:
        if saved_key == key: return value
    report key not found

DELETE(key):
    b = BUCKET(index(key))
    find pair with key equal to key
    if absent: report not found
    if present: remove that pair and decrement size once
~~~

Key invariants:

- Each distinct key appears in **at most one pair** across the entire table.
- Pair \((k,v)\) always resides in the bucket determined by the **current mapping function**.
- `size` equals the number of distinct keys, **not** total `PUT` calls.
- Updating an existing key's value must not alter key count.
- Deleting a key must not accidentally delete another pair sharing its hash code.

### 5.3. Complexity by Chain Length

If the target bucket holds \(b\) pairs in a linear list, lookup or deletion can require \(O(b)\) key comparisons. In the worst case, all \(n\) keys land in one bucket, giving:

\[
T_{\mathrm{worst}}(n)=\Theta(n)
\]

comparisons for an unsuccessful lookup in that bucket, assuming constant-cost comparisons.

Under suitable uniform-hashing assumptions, **expected** bucket length is near \(\alpha=n/m\); typical lookup cost in the uniform-hashing model is:

\[
E[T]=O(1+\alpha)
\]

for index calculation and bucket scanning, when hashing/key comparison is constant cost. Maintaining \(\alpha\le c\) for constant \(c\) is commonly summarized as **\(O(1)\) expected time**.

**Do not drop "expected/assumed."** If keys are adversarially structured or systematically collide, time can degrade to linear.

### 5.4. Other Bucket Substructures

The name "chaining" suggests linked lists, yet buckets may use dynamic arrays, pair lists, or other search structures. Some systems convert overly long buckets into balanced trees to improve heavy-collision cases under specific conditions.

Analysis must then consider the **actual substructure**, key comparisons, and conversion thresholds; do not assume every hash table uses trees or shares identical worst-case guarantees.

## 6. A Simple Hash Table Implementation in Python

The code below intentionally restricts **keys to integers** and uses `key % capacity` to illustrate bucket mechanics clearly. This is an educational example, **not a replacement for Python `dict` in applications**, because the illustrative hash easily collides on patterned inputs.

~~~python
class IntHashMap:
    """Illustrative hash table: chaining, int keys, arbitrary values."""

    def __init__(self, capacity: int = 7):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        self._buckets = [[] for _ in range(capacity)]
        self._size = 0

    def _index(self, key: int) -> int:
        if type(key) is not int:
            raise TypeError("Key must be int")
        return key % len(self._buckets)

    def _grow(self) -> None:
        old_buckets = self._buckets
        new_capacity = 2 * len(old_buckets)
        self._buckets = [[] for _ in range(new_capacity)]

        # Rehash all keys under the new capacity.
        for bucket in old_buckets:
            for key, value in bucket:
                index = self._index(key)
                self._buckets[index].append((key, value))
        # _size unchanged: key count remains the same.

    def put(self, key: int, value) -> None:
        bucket = self._buckets[self._index(key)]

        for i, (saved_key, _) in enumerate(bucket):
            if saved_key == key:
                bucket[i] = (key, value)
                return  # update, do not increment key count

        # Illustrative load threshold: grow if load exceeds 3/4.
        if 4 * (self._size + 1) > 3 * len(self._buckets):
            self._grow()
            bucket = self._buckets[self._index(key)]

        bucket.append((key, value))
        self._size += 1

    def get(self, key: int):
        bucket = self._buckets[self._index(key)]
        for saved_key, value in bucket:
            if saved_key == key:
                return value
        raise KeyError(key)

    def delete(self, key: int) -> None:
        bucket = self._buckets[self._index(key)]
        for i, (saved_key, _) in enumerate(bucket):
            if saved_key == key:
                bucket.pop(i)
                self._size -= 1
                return
        raise KeyError(key)

    def __len__(self) -> int:
        return self._size


table = IntHashMap(capacity=7)
table.put(10, "A")
table.put(17, "B")
table.put(24, "C")

assert len(table) == 3
assert table.get(17) == "B"
assert table.get(24) == "C"

table.put(17, "B2")
assert len(table) == 3  # update does not insert a new key
assert table.get(17) == "B2"

table.delete(17)
assert len(table) == 2
try:
    table.get(17)
except KeyError:
    print("Key 17 was deleted")
~~~

### 6.1. Why Raise `KeyError` Instead of Always Returning `None`?

A map value might **actually be `None`**. If `get` returned `None` when a key is absent, callers could not distinguish "key missing" from "key exists with value None." This example picks `KeyError` to separate them clearly. Other APIs may use a dedicated sentinel or return `(found, value)`; the essential requirement is an **unambiguous contract**.

### 6.2. Why Look Up the Key Before Incrementing `size`?

A standard map allows updates:

~~~python
table.put(10, "A")
table.put(10, "A-new")
~~~

After both calls, there is still **one key 10**. If every `put` incremented the count, load factors and statistics would drift; it might even introduce two pairs for the same key, causing inconsistent lookups.

### 6.3. Why Does Resizing Require Rehashing?

Slot position depends on `capacity`:

\[
index_m(k)=k\bmod m.
\]

For instance, `24 % 7 = 3` whereas `24 % 14 = 10`. Increasing bucket count from 7 to 14 without **moving** the key-24 pair to its new bucket causes lookups modulo 14 to check bucket 10 and miss the pair sitting in bucket 3.

Hence `_grow` must recompute positions under the new capacity for every pair; **merely appending empty buckets is insufficient**.

### 6.4. Cost of the Illustrative Version

With machine integers and constant-cost indexing:

- Scanning one bucket costs linear in the bucket's items, worst-case \(O(n)\).
- Rehashing on growth traverses existing pairs and creates new buckets, costing \(O(n+m)\) at resize time (where \(m\) is old bucket count).
- With favorable key distribution and bounded load factor, inserts have small expected cost; across a long enough sequence, doubling capacity amortizes resize work to **\(O(1)\) expected amortized** under suitable models.

Specifically for `key % capacity` here, uniform distribution **is not guaranteed**. Certain keys may continue colliding en masse across multiple doublings; thus do not turn idealized expected analysis into a guarantee for all inputs to this educational code.

## 7. Open Addressing: Finding the Next Slot Inside the Table

Instead of storing a list of pairs per bucket, **open addressing** stores key–value pairs directly inside the table's slot array.

When the starting slot is occupied by another key, the algorithm probes **a sequence of positions** defined by the hash function, table size, and probing rule. Lookup, update, and deletion must follow **the exact same probe sequence**.

### 7.1. Linear Probing

With an \(m\)-slot table and starting slot \(h(k)\), the probe sequence is:

\[
p(k,i)=(h(k)+i)\bmod m,
\qquad i=0,1,\ldots,m-1.
\]

Each step checks the next slot circularly; reaching the end wraps around to the front. To avoid infinite loops when full or malformed, implementations should cap probe steps, e.g., at \(m\) steps in this model.

### 7.2. Step-by-Step Insertion Trace

Using \(m=7\), \(h(k)=k\bmod7\), insert `10`, `17`, `24`, `5`, `12` sequentially:

| Key | Start slot | Slots probed | Actual slot stored |
|---:|---:|---|---:|
| 10 | 3 | 3 (empty) | 3 |
| 17 | 3 | 3 (occupied), 4 (empty) | 4 |
| 24 | 3 | 3, 4 (occupied), 5 (empty) | 5 |
| 5 | 5 | 5 (occupied), 6 (empty) | 6 |
| 12 | 5 | 5, 6 (occupied), 0 (empty) | 0 |

Final table:

~~~text
Index:   0    1      2      3    4    5    6
Key:    12  EMPTY  EMPTY   10   17   24    5
~~~

Looking up `12`: starts at `12 % 7 = 5`, inspects slot 5 (key 24), slot 6 (key 5), then slot 0 (key 12). Never inspect only the first slot and wrongly report key 12 absent.

Looking up `19` starting at `5`: encounters keys 24, 5, 12, then slot 1 which was never used. Reaching a **truly never-used empty slot** in this model's probe sequence lets us conclude key 19 does not exist, provided the table was built and updated consistently.

### 7.3. Clustering

Linear probing can create **contiguous runs of occupied slots**. When multiple keys start in or probe into the same run, new insertions lengthen the cluster, increasing probe lengths. This is commonly called *primary clustering*.

Thus even if a hash function spreads starting slots across many indices, the **probing strategy** itself shapes probe distributions. Do not evaluate table quality solely by initial bucket collision rates.

## 8. Correct Deletion in Open Addressing: Empty Slots Differ from Tombstones

Deleting an element in chaining usually just removes the pair from its bucket. In open addressing, **deleting by turning a slot into "never-used empty"** can break probe chains for other keys.

### 8.1. Small Counterexample

Table \(m=7\), linear probing, inserted:

- `10` at slot 3;
- `17` collided at 3, placed at slot 4;
- `24` collided at 3 and 4, placed at slot 5.

~~~text
slot:   0     1     2     3    4    5     6
before: EMPTY EMPTY EMPTY 10   17   24  EMPTY
~~~

If `17` is deleted by **setting slot 4 to EMPTY**, then looking up `24`:

1. Compute `24 % 7 = 3`.
2. Slot 3 holds key 10 ⇒ continue.
3. Slot 4 is EMPTY ⇒ lookup concludes key 24 is absent.
4. Yet key 24 still sits at slot 5.

The algorithm **lost lookup correctness** even though key 24's entry was never deleted.

### 8.2. Tombstones: Previously Used but Deleted Slots

A common solution uses three states:

- **EMPTY:** never occupied during the current table build/cleanup cycle.
- **OCCUPIED:** currently holds a key–value pair.
- **DELETED/TOMBSTONE:** previously held an entry, deleted, yet leaves a marker so lookups do not stop prematurely.

~~~text
slot:   0     1     2     3       4        5     6
after: EMPTY EMPTY EMPTY  10   DELETED    24   EMPTY
~~~

Looking up key 24 **skips past** the tombstone at slot 4 and reaches slot 5. When inserting a new key, tombstones can normally be **reused**, provided the algorithm probes far enough to avoid creating duplicate entries for the same key.

### 8.3. Crucial Stopping Conditions During Lookup

A correct linear probing lookup distinguishes:

1. **OCCUPIED slot with matching key** ⇒ found.
2. **OCCUPIED slot with different key** ⇒ continue probing.
3. **DELETED slot** ⇒ continue probing; insufficient to conclude absence.
4. **Never-used EMPTY slot** ⇒ conclude key is absent under valid table invariants.
5. **All \(m\) positions checked without finding** ⇒ conclude key is absent or handle full-table condition.

If too many tombstones accumulate, probe lengths grow even when live element count is small. Some implementations perform **rehash/cleanup** to clear tombstones; some variants shift elements backward after deletion under careful invariants, though elements cannot be shifted arbitrarily without breaking correctness.

### 8.4. Quadratic Probing and Double Hashing

Beyond linear probing, other probe sequences exist:

**Quadratic probing:**

\[
p(k,i)=(h(k)+c_1 i+c_2 i^2)\bmod m.
\]

**Double hashing:**

\[
p(k,i)=(h_1(k)+i\cdot h_2(k))\bmod m.
\]

These reduce certain clustering patterns but carry design constraints. For instance, in double hashing, for the probe sequence to visit **every slot** modulo \(m\), step size \(h_2(k)\) must be coprime with \(m\). In quadratic probing, not all choices of \(c_1,c_2,m\) cover all \(m\) slots.

**Never assume "changing the probing formula guarantees finding a free slot"**; one must prove that the probing rule and load-limit policy guarantee valid search/insertion across allowed table states.

## 9. Load Factor and Why Tables Must Grow

The **load factor** is defined as:

\[
\alpha=\frac{n}{m},
\]

where \(n\) is the number of distinct stored keys and \(m\) is the number of buckets/slots.

| \(n\) | \(m\) | \(\alpha\) | Meaning |
|---:|---:|---:|---|
| 3 | 12 | 0.25 | Few items relative to slots |
| 6 | 12 | 0.50 | Half-full ratio by item count |
| 9 | 12 | 0.75 | Relatively high load in many open-addressing designs |
| 12 | 12 | 1.00 | Single-item-per-slot open addressing has no free slots left |
| 18 | 12 | 1.50 | Chaining can still store items as buckets hold multiple pairs |

**Note:** In chaining, `alpha=0.75` **does not mean** 75% of buckets are non-empty: some buckets may be empty while others hold multiple items. \(\alpha\) is the **average items per bucket**, not the fraction of occupied buckets.

### 9.1. Chaining: Cost Typically Depends on \(1+\alpha\)

When keys distribute sufficiently evenly, expected comparisons in a bucket scale with \(\alpha\). Basic expected model:

\[
E[T_{\mathrm{lookup}}]=O(1+\alpha).
\]

Keeping \(\alpha\) below a constant by growing \(m\) with \(n\) keeps expected lookup cost at \(O(1)\), **not** a \(O(1)\) worst-case guarantee.

### 9.2. Open Addressing: Cost Rises Sharply Near Full

In open addressing, probe chains lengthen rapidly as free slots vanish. Under an **idealized uniform hashing model** for open addressing, a classic bound on **expected probes for an unsuccessful search** is:

\[
E[\text{probes}_{\mathrm{unsuccessful}}]
\le\frac{1}{1-\alpha},\qquad 0\le\alpha<1.
\]

At \(\alpha=0.5\), the bound is 2; at \(\alpha=0.9\), the bound is 10. This is a **result of an idealized model**, not a universal bound for every probing rule or key distribution. In particular, **linear probing** suffers clustering and requires its own specialized analysis.

Near or at full capacity, an insertion may visit many slots or fail to find space. Thus open addressing typically **grows capacity well before reaching 1.0** and may clear tombstones after heavy deletions.

### 9.3. Resizing and Rehashing

To increase \(m\), the table must:

1. Allocate new storage/buckets of the new size.
2. Iterate over every existing pair.
3. Compute new positions using the **new size and rule**.
4. Re-insert pairs under the collision strategy.
5. Preserve key counts, values, and invariants; clear tombstones if using open addressing.

Integer example:

\[
24\bmod7=3,\qquad24\bmod14=10.
\]

Expanding slots while leaving key 24 at slot 3 causes lookups under the new size to fail. **Rehashing is real work**, costing \(\Theta(n+m)\) to rebuild an \(m\)-slot table holding \(n\) items when each pair is handled in constant time.

### 9.4. Why Is Insertion Still Described as Having Small Amortized Cost?

Suppose the table **grows exponentially** upon crossing a fixed load threshold, with well-behaved keys/hashes. Routine inserts do not rehash; occasionally one insert triggers rehashing **all** keys.

If the table grows from 8 to 16, 32, 64, ..., total items moved across a growth sequence are bounded by a geometric series:

\[
8+16+32+\cdots+2^k=O(2^k).
\]

Since total insertions reaching capacity \(2^k\) are of the same order under a fixed load threshold, **reallocation work amortizes** across many inserts. Combined with fast bucket/slot probing assumptions, insertion is commonly described as **\(O(1)\) expected amortized**.

This **does not say every insert is \(O(1)\)**. An insert triggering rehash costs \(O(n)\), and colliding keys can force long probes. If shrinking is also supported, grow/shrink thresholds must avoid thrashing when counts oscillate near a threshold.

## 10. Complexity: Expected Differs from Worst Case

Complexity statements are meaningful only when specifying **key model**, **hash function**, **load factor**, **operation type**, and whether table creation/rehashing is included.

| Operation | Expected with good hash distribution & bounded load | Possible worst case |
|---|---|---|
| Lookup key | \(O(1)\) | \(O(n)\) from heavy collisions/long probes |
| Check membership | \(O(1)\) | \(O(n)\) |
| Insert new key | \(O(1)\) expected amortized with proper resizing | \(O(n)\) or more depending on implementation/hash |
| Update existing key | \(O(1)\) expected | \(O(n)\) |
| Delete key | \(O(1)\) expected | \(O(n)\), or cleanup/rehash cost |
| Iterate all keys/values | At least \(\Omega(n)\) to emit \(n\) items | Can also depend on slot count \(m\), e.g. scanning whole table |
| Build from \(n\) keys | \(O(n)\) expected under suitable conditions | Depends on collisions, resizing, and key costs |

**Bounds in the table are guidelines for typical hash table models**, not blanket guarantees across all implementations. Systems using balanced trees in buckets, hardened hashing, or other schemes yield different bounds. Also separate **hash computation cost** of a key from **bucket/probe scanning cost**.

### 10.1. Hashing and Comparison Cost for Long Keys

Suppose a key is a string of \(L\) characters. A hash function must read/process its content appropriately; computing the hash code **the first time** typically requires work scaling with \(L\), such as \(O(L)\) for a character-by-character pass.

Thus looking up a table of \(n\) long strings cannot be called **\(O(1)\) in every size measure**. Distinguish:

- \(O(1)\) **expected bucket/probe accesses** assuming constant-cost key hashing and comparison;
- hash computation cost \(H(L)\);
- key equality comparison cost \(E(L)\), up to \(O(L)\) for strings differing near the end;
- memory/allocation/copying and Unicode semantics if applicable.

In a simple model, total cost can be framed as:

\[
T_{\mathrm{lookup}}\approx H(L)+
E[\text{candidates checked}]\cdot E(L),
\]

noting this is a **cost breakdown**, not a universal exact probability formula for all key types.

### 10.2. Expected, Amortized, and Worst-Case Are Three Layers of Concepts

- **Expected:** averaged over an explicitly stated random distribution, such as a hash family or input model.
- **Amortized:** spreads expensive work over **a sequence of operations**, such as exponential table expansion.
- **Worst-case:** examines the single operation or input sequence yielding the highest cost within scope.

A structure can achieve **\(O(1)\) expected amortized** while occasionally running an insert that rehashes many items. Never turn an expected-time statement into an absolute real-time per-request latency guarantee.

### 10.3. Is a Hash Table Faster Than Every Other Data Structure?

No. If you need **sorted key traversal**, min/max key lookup, range queries \([a,b]\), or finding the next ordered key, ordinary hash tables do not maintain key order.

A balanced search tree supports \(O(\log n)\) worst-case lookup/insert/delete under appropriate assumptions and handles ordered queries naturally. A sorted array supports \(O(\log n)\) binary search, though middle insertion costs \(\Theta(n)\) due to shifting. Hash tables shine at **exact-match lookup**, not every query kind.

## 11. Hashable Keys and Equality Relations

A hash table must know when two keys represent **the same key under its contract**. Core requirement:

\[
k_1=k_2\ \Longrightarrow\ h(k_1)=h(k_2).
\]

If two equal keys produce different hash codes, they can land in different slots, causing duplicate entries or failed lookups.

**The converse need not hold:**

\[
h(k_1)=h(k_2)\ \not\Rightarrow\ k_1=k_2.
\]

That is precisely why collisions must be handled.

### 11.1. Properties of a Good Key

- **Stable equality:** while stored, attributes participating in equality do not change in ways that break the rule.
- **Stable hash code:** the same logical key yields compatible hashes on insert and lookup over the table's scope.
- **Consistent equality relation:** custom key types should be reflexive, symmetric, and transitive per domain semantics; never inconsistent.
- **Acceptable hash cost and distribution:** overly slow hashes or heavy collisions negate lookup benefits.
- **Do not equate reference identity with value equality** if two distinct objects with equivalent contents should count as the same key.

For example, if student IDs are case-insensitive in the domain, normalize `"sv07"` and `"SV07"` consistently. String normalization, Unicode forms, and whitespace need explicit rules; otherwise two layers may treat them as different keys.

### 11.2. How Do Mutable Keys Cause Bugs?

Suppose a key has field `code` used to compute its hash. If inserted when `code="SV07"` and then mutated to `code="SV08"`, the slot where it sits may **no longer match** its new hash code. The table may fail to find the entry even through that very object, causing erratic behavior.

Therefore, for value-keyed hash tables, use keys that **do not mutate components participating in hash/equality** while stored. In Python, built-ins `str`, `int`, and tuples of hashable elements work well; `list` and `dict` are unhashable by default.

### 11.3. Python: `dict` Keys and `set` Elements

~~~python
counts = {"apple": 2, "banana": 1}

counts["apple"] += 1
counts["orange"] = 1

print(counts["apple"])          # 3
print("banana" in counts)       # True
print(len(counts))              # 3

unique = {"apple", "banana", "apple"}
print(len(unique))              # 2
~~~

A dictionary stores **one value per distinct key**, whereas a set stores **distinct elements** (conceptually a hash table of keys without business values).

~~~python
valid_key = ("SV07", 2026)
data = {valid_key: "Registered"}

# Lists and dicts cannot be used directly as keys:
# data[["SV07", 2026]] = "..."  # TypeError: unhashable type: 'list'

# A tuple containing a list is also unhashable:
# data[("SV07", [2026])] = "..."  # TypeError
~~~

Hashability **does not depend only on the outer container**. A tuple containing an unhashable element cannot serve as a key.

### 11.4. Rules for User-Defined Types

In Python, when defining `__eq__` by content on a class intended for use as keys, design `__hash__` to be **consistent with equality**.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class StudentKey:
    school: str
    student_id: str


a = StudentKey("HCM", "SV07")
b = StudentKey("HCM", "SV07")

assert a == b
assert hash(a) == hash(b)

directory = {a: "Lan"}
assert directory[b] == "Lan"
~~~

For `dataclass(frozen=True)` with hashable fields, Python generates compatible hash/equality behavior. Note that `frozen=True` only prevents field reassignment at the class level; it **does not enforce deep immutability** if a field holds a mutable object.

### 11.5. Two Surprising Python Details

**Booleans and integers:**

~~~python
print(True == 1)       # True
print(hash(True) == hash(1))  # True

d = {True: "yes"}
d[1] = "one"
print(len(d))          # 1
~~~

In Python, `True` and `1` compare equal via `==`, so they do not become two distinct keys in a normal dictionary. If domain logic must distinguish "flag True" from "numeric code 1," wrap keys explicitly, e.g., with a type tag.

**Hash codes are not persistent IDs:**

~~~python
key = "SV07"
print(hash(key))  # Do not store as a stable identifier across processes
~~~

Some types like strings randomize hashes per process in standard Python versions; `hash(key)` must never be persisted as a storage ID, network contract, or uniqueness proof. Use explicit business identifiers, store original keys, and choose purpose-built hashing mechanisms for integrity checks.

### 11.6. Special Floating-Point Cases

Floating-point `NaN` has unusual comparison behavior, such as `nan != nan` under IEEE 754 semantics. When using floats, null/NaN data, or rounded keys, **explicitly define when two keys are "equal."** Never assume all numeric values obey simple mathematical integer equality.

## 12. Insertion and Lookup with Untrusted Inputs

### 12.1. Hash-Flooding Collision Attacks

If a system accepts thousands of externally controlled keys, an attacker can craft keys that collide into a few buckets. If each bucket uses a linear list, insertions and lookups can become very costly:

\[
1+2+\cdots+n=\Theta(n^2)
\]

key comparisons for an adversarial insertion sequence, excluding decoding or payload costs. This can exhaust CPU and cause **denial of service**.

Mitigations depending on the system include:

- Using appropriate hash functions and mixing, possibly with unpredictable **seeds/secrets**, to hinder crafted collisions.
- Limiting key count, key length, request size, and processing time.
- Monitoring collision/load rates if supported by structures and observability tools.
- Choosing bucket structures or fallbacks with better worst-case bounds under adversarial data.
- Applying quotas, rate limits, and operational defenses matched to input sources.

Never expose a function like sum-of-character-codes modulo m on a public API assuming it is safe against adversarial input.

### 12.2. Randomized Hashing Does Not Replace Validation

Randomized hashing mitigates certain attacks, yet does not stop multi-gigabyte payloads, deeply nested structures, or other abusive queries. Systems still require **size contracts, input validation, and resource limits**.

### 12.3. Hash Codes Are Not Security Boundaries

Never use Python's `hash(password)` to store passwords. Data-structure hashes lack the properties, stable format, and deliberate slowness required for password storage. Use a **dedicated password-derivation function** per current security standards.

Never use `hash(key)` in place of access control or signature verification. A matching hash code does not prove a caller is authorized to use that key.

## 13. Common Hash Table Applications

### 13.1. Frequency Counting

Given a list of words, count occurrences of each word:

~~~python
words = ["orange", "apple", "orange", "pear", "apple", "orange"]
frequency: dict[str, int] = {}

for word in words:
    frequency[word] = frequency.get(word, 0) + 1

print(frequency)
# {"orange": 3, "apple": 2, "pear": 1}
~~~

When checking `word` in the dictionary, the hash table quickly finds its current count by key. Under constant-cost hashing/comparison, good distribution, and bounded load, `n` updates typically take **\(O(n)\) expected time** and \(O(u)\) space for \(u\) distinct words.

If words are long, include hashing/comparison and string storage costs. For **case-insensitive or accent-insensitive counting**, define normalization before computing keys; hash tables do not decide linguistic semantics.

Python's standard library offers `collections.Counter` for the same task:

~~~python
from collections import Counter

counted = Counter(words)
assert counted["orange"] == 3
~~~

### 13.2. Deduplicating While Preserving First-Seen Order

If using `set(words)` for distinct values, **do not** treat a set's iteration order as a guaranteed original order.

A way to preserve first-appearance order:

~~~python
def unique_in_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)

    return result


assert unique_in_order(["a", "b", "a", "c", "b"]) == ["a", "b", "c"]
~~~

The contract satisfied: all output items are distinct, come from the input, and appear in first-seen order. Proof by invariant: after processing `i` elements, `seen` contains the exact set of distinct values in that prefix, and `result` lists them in first-appearance order.

When `n` items are hashable and well-distributed, expected time is usually \(O(n)\) with auxiliary space \(O(u)\) for \(u\) distinct values.

### 13.3. Hash Join

Suppose we must join a customers table with orders via `customer_id`.

A *hash join* outline:

1. Build a hash table mapping customer ID to customer record (or a list if keys are non-unique).
2. Scan each order and look up the matching customer in the hash table.
3. Emit joined rows when join conditions hold.

In an in-RAM model with cheap hashing/comparison, good distribution, and modest output size, building and probing relate to \(O(N+M)\) expected for \(N,M\) input rows, **plus output emission cost**.

Note that if a key appears \(a\) times on the left and \(b\) times on the right, joining on that key can emit up to \(a\times b\) rows for that key alone. Thus **output size** must be counted: one cannot claim every hash join takes \(O(N+M)\) total time regardless of output row count. DBMSs also face RAM, I/O, partitioning, and execution plan constraints.

### 13.4. Keyed Caches

A cache can map:

~~~text
cache_key = (user_id, locale, data_version)
value     = rendered_profile
~~~

A hash table speeds up key lookup at the data-structure level. However, a complete cache also requires:

- **Expiration policies** (*TTL*) or invalidation when source data changes.
- **Size limits** and eviction policies.
- **Synchronization** under concurrent access.
- **Distinguishing cache misses from valid `None`/null values**.
- **Authorization and cache partitioning** if keys span multiple users.

To achieve an LRU policy with expected constant-time access/update, a common design pairs a **hash table with a doubly linked list**, rather than expecting a hash table alone to provide LRU behavior.

### 13.5. Marking Visited Vertices in BFS/DFS

In graph traversal algorithms, `visited` can use a `set` or a Boolean array depending on how vertices are numbered:

~~~python
from collections import deque

def reachable(graph: dict[str, list[str]], start: str) -> set[str]:
    seen = {start}
    queue = deque([start])

    while queue:
        u = queue.popleft()
        for v in graph.get(u, []):
            if v not in seen:
                seen.add(v)
                queue.append(v)

    return seen
~~~

A hash set tracks visited vertices by string ID without renumbering upfront. Under suitable hashing models, each vertex enters `seen` once and neighbors are scanned accordingly, giving typical expected time \(O(V+E)\) over the explored component. If vertices are already dense integers in \([0,V)\), a Boolean array can be simpler with lower overhead.

### 13.6. Memoization and Intermediate Result Tables

When a pure function is called repeatedly with the **same arguments**, results can be cached:

~~~python
memo: dict[tuple[int, int], int] = {}

def cached_add(a: int, b: int) -> int:
    key = (a, b)
    if key not in memo:
        memo[key] = a + b
    return memo[key]
~~~

This simple example clarifies tuple keys. In real tasks, memoization pays off when the original computation is costlier than hashing, storing, and looking up; for adding two small integers, caching usually hurts. Keys must include **all inputs affecting the result**, otherwise distinct calls can wrongly reuse a cached output.

### 13.7. Distributed Hashing Is Not Identical to an Internal Hash Table

Distributed systems sometimes use **consistent hashing** to map keys or objects to servers so adding/removing a server avoids moving **every** key in a given model. This applies hashing to **data distribution across nodes**, which differs from collision resolution inside an in-RAM hash table.

Distributed systems must still address replication, node outages, failover, and consistency; hashing alone does not solve those problems.

## 14. When to Use a Hash Table vs. Another Structure?

### 14.1. Hash Tables vs. Linear Scan and Sorted Indices

| Scenario | Typically suitable structure | Reason |
|---|---|---|
| Exact lookup by ID on large, frequently updated dataset | Map / hash table | Fast expected lookup/insert/delete under good hashing |
| Very few items, very few queries | Simple list | Avoids index build and maintenance overhead |
| Integer keys in a small, dense range | Direct-address array | Worst-case \(O(1)\) access with no collisions, trading memory over key range |
| Sorted data, mostly reads and lookups | Sorted array + binary search | \(O(\log n)\) lookup, convenient sorted traversal |
| Range queries or ordered key traversal | Balanced search tree / B-tree index | Maintains key order |
| String prefix matching | Trie or prefix index | Exploits character structure |
| Approximate / distance-based search | Spatial structure/index per task | Standard hashes support exact key matching |
| Preserving insertion order of a key set | Ordered map or paired order structure | Never rely on bucket slots as business order |

### 14.2. Direct Addressing Is Not Hashing

If keys are integers from \(0\) to \(M-1\), we can create an array `slots` of length \(M\) and use:

~~~text
slots[key] = value
~~~

There are no collisions because every valid key owns **a dedicated position**. Indexed lookup is \(O(1)\) in the RAM model with no need for a hash function compressing a large key space into a small table.

However, if \(M\) is huge while only \(n\ll M\) keys are actually used, a direct array wastes \(O(M)\) space. A hash table trades memory proportional to the **entire possible domain** for memory proportional to **stored items**, in exchange for handling collisions and load.

### 14.3. Iteration Order Is Not Key Sort Order

In modern Python, dictionaries preserve **insertion order** by language contract, which does not mean keys are sorted ascending. A set makes no guarantee of stable business iteration order.

~~~python
prices = {"P21": 70000, "P07": 150000}

print(list(prices))    # Insertion order, not ascending by key
print(sorted(prices))  # ["P07", "P21"]
~~~

If order is required, specify whether it is **key order**, **insertion time**, or another priority field. If calling `sorted`, account for \(O(n\log n)\) sorting comparisons under the appropriate model rather than folding it into an \(O(1)\) hash lookup.

### 14.4. Asking the Right Questions Before Choosing

- Is the dominant operation **exact lookup**, **range query**, **prefix search**, or **min/max**?
- Are keys **stable, hashable, and easy to compare**?
- How large can the distinct key count grow? Are there memory limits?
- Is data externally controlled with a risk of deliberate collisions?
- Is traversal order or durable serialization required?
- Does lookup return a single value, a list of matches, or multiple values per key?
- Are per-operation worst-case latency bounds required, or are good expected/amortized bounds sufficient?
- Must indices stay synchronized with source data on updates?

Hash tables are powerful tools for key-based access, yet should not be chosen merely because someone heard "lookup is \(O(1)\)."

## 15. Invariants and Testing a Hash Table

### 15.1. Key and Placement Invariants

With chaining, we can verify:

\[
\forall (k,v)\in table,\quad
(k,v)\text{ lies in bucket }index_m(k).
\]

For a map with distinct keys:

\[
\forall k,\quad count(k)\le1.
\]

With open addressing, additional invariants require:

- Every live pair sits along the **probe sequence** of its key.
- When searching for an existing key, the algorithm does not hit an `EMPTY` slot before reaching the slot holding that key.
- Tombstones are not treated as never-used empty slots during lookup.
- `size` counts strictly `OCCUPIED` slots, excluding tombstones.
- On rehash, every existing pair is reinserted under the new table size.

An implementation can pass simple smoke tests yet violate invariants after **insert → delete → insert → resize** sequences.

### 15.2. Reference-Model Testing Using a Dictionary

For a custom hash table exposing `put/get/delete`, Python's dictionary can act as a reference model over a simple key domain:

~~~python
table = IntHashMap(capacity=7)
reference: dict[int, str] = {}

operations = [
    ("put", 10, "A"),
    ("put", 17, "B"),
    ("put", 24, "C"),
    ("put", 10, "A2"),
    ("delete", 17, None),
    ("put", 31, "D"),
    ("put", 38, "E"),
    ("put", 45, "F"),
    ("put", 52, "G"),  # 6th distinct key: triggers expansion from 7 buckets
]

for operation, key, value in operations:
    if operation == "put":
        table.put(key, value)
        reference[key] = value
    else:
        table.delete(key)
        del reference[key]

    assert len(table) == len(reference)
    for saved_key, saved_value in reference.items():
        assert table.get(saved_key) == saved_value

for absent_key in (17, 99):
    assert absent_key not in reference
    try:
        table.get(absent_key)
    except KeyError:
        pass
    else:
        raise AssertionError("Must report missing key")
~~~

This tests against a **reference model** on selected cases, not a formal proof for all inputs. Testing should also cover:

- Empty table and missing-key lookups.
- Repeatedly updating a key without growing `len`.
- Negative keys, zero, very large keys, and keys sharing buckets.
- Deleting the first/middle/last entry in a bucket.
- Deleting absent keys; re-inserting previously deleted keys.
- Growing the table and verifying **every** prior pair remains reachable.
- For open addressing: `EMPTY`, `DELETED`, probe wrap-around past table end, nearly full tables, and probe-limit termination.
- Mutable or special key types if the API supports them.
- Keys/values involving `None` to avoid confusing them with "key absent."

### 15.3. Property-Based Testing

Properties that should hold for any valid operation sequence:

1. **Overwrite update:** `put(k,v1); put(k,v2); get(k) == v2` and count does not increase on the second call.
2. **Lookup after insert:** after `put(k,v)`, `get(k)` returns `v` until a subsequent update/delete on `k`.
3. **Independence of colliding keys:** deleting `k1` never removes `k2` when `k1 != k2` even if `index(k1)==index(k2)`.
4. **Resize preserves mapping:** `rehash` leaves the logical set of pairs unchanged.
5. **Delete then lookup:** after `delete(k)`, looking up `k` reports absent until re-inserted.
6. **No duplicate key inflation:** after \(r\) calls to `put` with the same key, `len` grows by at most 1.
7. **Termination of probing:** in open addressing, probe count is bounded by probe-sequence coverage and table state.

Randomized `put/get/delete` sequences compared against a reference model—with **counterexample shrinking** on failure—effectively uncover subtle bugs in long operation sequences.

## 16. Typical Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Equating hash code with key | Collisions mix up data | Keep and compare actual keys |
| Equating starting slot with sole storage spot | Fails to locate keys that probed onward | Properly implement chaining/open addressing |
| Using `sum(ord) % m` on untrusted data | Many strings trivially collide | Proper hash function and resource limits |
| Assuming distinct keys never collide | Data loss on collision | Handle collisions as normal behavior |
| Appending an existing key as a new entry | Multiple records for one key | Check equality before inserting |
| Clearing linear-probed slot to EMPTY on delete | Breaks probe chains to later keys | Use tombstones or invariant-preserving shifting |
| Stopping lookup at a tombstone | False-negative missing key | Keep probing; stop only on true EMPTY or full scan |
| Probing endlessly when table is full | Infinite loop | Bound probe attempts and resize appropriately |
| Choosing a probe rule that fails to cover all slots | Free slots exist yet insertion fails | Prove coverage / choose valid parameters |
| Growing capacity without rehashing | Old keys sit at wrong modulo indices | Re-distribute all live pairs |
| Claiming \(O(1)\) guarantees every query | Ignores collisions and key cost | State expected, load, and model assumptions |
| Treating `alpha` as non-empty bucket ratio in chaining | Misinterprets load | \(\alpha=n/m\) is average entries per bucket |
| Using lists as Python dict keys | Unhashable error, or mutable semantics | Use hashable, stable keys |
| Writing `__eq__` with inconsistent `__hash__` | Broken lookups or duplicate keys | Maintain \(a==b\Rightarrow hash(a)==hash(b)\) |
| Using `hash()` as a persistent ID | Values change across runs and collide | Store real domain keys/IDs |
| Returning `None` for missing when `None` is valid | Ambiguous states | Sentinel, KeyError, or found/value pair |
| Expecting hash tables to sort keys | Wrong report/result order | Use ordered structure or explicit sort |
| Counting keys while ignoring key length | Underestimates hash/equality cost | Account for byte/bit lengths of keys |
| Using hash tables for all range queries | Ignores key ordering | Pick trees/ordered indices when appropriate |
| Forgetting bounds on external API inputs | Risk of hash-flooding and exhaustion | Apply limits and protective measures |

## 17. Practice Exercises with Guided Solutions

Compute positions and trace each step **before reading the solutions**. Whenever evaluating complexity, state assumptions on hashing, key comparison, and collision distribution.

### Exercise 1 — Computing Indices and Finding Collisions

A table has 7 buckets, using `index(k)=k%7`. Insert integer keys `10, 17, 24, 5, 12`.

**Task:** Compute the starting index of each key. Which keys collide?

**Guided solution:**

| Key | 10 | 17 | 24 | 5 | 12 |
|---:|---:|---:|---:|---:|---:|
| Index | 3 | 3 | 3 | 5 | 5 |

Keys 10, 17, 24 share bucket 3; keys 5, 12 share bucket 5. Collisions occur even though total keys are fewer than buckets.

### Exercise 2 — Scanning a Bucket in Chaining

With \(m=7\), pairs are appended to the end of the appropriate bucket list in order:

~~~text
(10,"A"), (17,"B"), (24,"C"), (31,"D")
~~~

**Task:** After insertion, what does bucket 3 hold? Searching for key 24 in stored order requires how many key comparisons?

**Guided solution:** Bucket 3 holds `[(10,"A"),(17,"B"),(24,"C"),(31,"D")]`. Looking up 24 compares against 10, 17, 24 in order—**3 comparisons** total—returning `"C"`. Prepending at the front of the list would yield a different order and comparison count; thus bucket insertion policy must be specified.

### Exercise 3 — Updating a Colliding Key

A map stores:

~~~text
10 -> "A"
17 -> "B"
24 -> "C"
~~~

All three keys share one bucket. Execute `put(17,"B2")`.

**Task:** What is the new element count? How do values for 10, 17, and 24 change?

**Guided solution:** Count remains **3**; only key 17's value changes to `"B2"`. Values for 10 and 24 stay unchanged. Matching hash codes **do not** imply equal keys; actual keys must be compared.

### Exercise 4 — Linear Probing Wrapping Past Table End

An initially empty 7-slot table uses `index(k)=k%7` and linear probing \((index(k)+i)\%7\). Insert `10,17,24,5,12`.

**Task:** Which key lands at slot 0? Which slots must be checked to look up that key?

**Guided solution:** After sequential insertions:

~~~text
slot: 0     1      2      3    4    5    6
key: 12   EMPTY  EMPTY   10   17   24    5
~~~

Key `12` starts at slot 5, finds 5 and 6 occupied, and wraps past the end to store at slot **0**. Lookup must check **5 → 6 → 0**, not just slot 5.

### Exercise 5 — Why Is Clearing a Slot to EMPTY Wrong?

Using the table from the previous exercise, delete `17` at slot 4 and set slot 4 to EMPTY.

**Task:** How does looking up key 24 break? What state should be used?

**Guided solution:** Looking up 24 starts at slot 3 (key 10), hits EMPTY at slot 4, and falsely reports absent, even though 24 sits at slot 5. Slot 4 must be marked **DELETED/TOMBSTONE** (or elements shifted via an invariant-preserving deletion algorithm); lookups encountering tombstones must keep probing.

### Exercise 6 — Computing Load Factor

A table has \(m=20\) buckets and \(n=15\) distinct keys.

**Task:** Compute \(\alpha\). After updating an existing key's value, what is \(\alpha\)? What if a new key is inserted?

**Guided solution:**

\[
\alpha=\frac{15}{20}=0.75.
\]

Updating an existing key does not increase \(n\), so \(\alpha=0.75\). Inserting a new key without resizing yields:

\[
\alpha'=\frac{16}{20}=0.80.
\]

Depending on policy, the table might **rehash and grow \(m\)** before or after that insert, leaving the actual resulting load factor below 0.80.

### Exercise 7 — Chaining with \(\alpha>1\)

18 keys are stored in a chaining table with 12 buckets.

**Task:** Why can \(\alpha=1.5\) still be valid? Does it mean every bucket holds 1 or 2 keys?

**Guided solution:** Chaining allows multiple pairs per bucket; \(\alpha=18/12=1.5\) is only the **average keys per bucket**, imposing no specific distribution. Empty buckets and very long buckets can still exist. Uniform hashing models estimate expected length, not guarantee near-uniformity on every bucket.

### Exercise 8 — Rehashing When Growing Capacity

Key 24 is stored in a 7-bucket table at bucket 3 modulo 7. Buckets expand to 14.

**Task:** What is the new index of key 24? What happens if 7 empty buckets are appended without moving pairs?

**Guided solution:**

\[
24\bmod14=10.
\]

The key must move to the bucket/probe chain starting at index 10. Leaving it at bucket 3 causes modulo-14 lookups to falsely report the key missing. Therefore **existing keys must be rehashed**.

### Exercise 9 — Do Equal Hash Codes Prove Equal Keys?

Suppose \(h(a)=h(b)=105\).

**Task:** Can we conclude \(a=b\)? Which logical direction must hold for objects used as keys?

**Guided solution:** We cannot conclude \(a=b\), as this may be a collision. Consistent hashing and equality require:

\[
a=b\Rightarrow h(a)=h(b).
\]

The converse is not required. To verify a matching key, check equality on candidates.

### Exercise 10 — Which Python Keys Cannot Be Used Directly?

Consider:

~~~python
keys = [
    "SV07",
    17,
    ("SV07", 2026),
    ["SV07", 2026],
    ("SV07", [2026]),
]
~~~

**Task:** Classify which values can serve as built-in `dict` keys under default semantics.

**Guided solution:** The string, integer, and string+int tuple are hashable. The list is unhashable; the tuple containing a list is also unhashable, since hashability requires every component participating in hashing to be hashable. Being hashable does not automatically make a value domain-valid or safe as a persistent ID.

### Exercise 11 — Boolean and Integer Keys

Given:

~~~python
mapping = {True: "A"}
mapping[1] = "B"
~~~

**Task:** What is `len(mapping)` in Python? Why?

**Guided solution:** **1**, because `True == 1` with compatible hash codes. The dictionary updates the existing logical key rather than adding a second key. If business rules require distinguishing types, add type tags like `("bool", True)` and `("int", 1)`.

### Exercise 12 — Negative Integer Keys

With an \(m=7\) table, apply Python `key % 7`.

**Task:** Which index does key `-1` map to? Why must one not assume the index is negative?

**Guided solution:** In Python, `-1 % 7 == 6`, because remainder takes the sign of the positive divisor. Thus the index is **6**, within 0 through 6. When translating to other languages, check their remainder rules and normalize indices if modulo can return negative values.

### Exercise 13 — Worst-Case Cost Analysis

A chaining table holds \(n\) pairs and the hash function sends **all keys to the same bucket**. Each bucket uses a linear list.

**Task:** How many key comparisons does an unsuccessful lookup take? What is the order of total comparisons to insert \(n\) distinct keys sequentially if each insert checks for duplicates?

**Guided solution:** An unsuccessful lookup in that bucket takes **\(n\)** comparisons. When the \(i\)-th insert checks \(i-1\) existing keys, total comparisons are:

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}2=\Theta(n^2).
\]

This illustrates the contrast between expected \(O(1)\) per operation under good distribution assumptions and **worst-case** behavior under concentrated collisions.

### Exercise 14 — Comparing Hash Tables with Binary Search

There are \(n\) fixed keys, already sorted, needing **range queries** \([a,b]\), not just exact key lookup.

**Task:** Should a hash table automatically be assumed best because exact lookup is typically \(O(1)\) expected?

**Guided solution:** No. Standard hash tables do not support direct ordered key traversal; range queries could scan many keys. A sorted array/balanced tree or B-tree index can locate bounds and scan the matching range. Account for output count \(k\) and choose structures matching **actual operations**.

### Exercise 15 — Frequency Counting and Preserving Order

Input `["b", "a", "b", "c", "a"]`.

**Task:** Write each word's occurrence count and the list of distinct values in first-appearance order.

**Guided solution:** Frequency map:

~~~text
"b" -> 2
"a" -> 2
"c" -> 1
~~~

Distinct list in first-appearance order: `["b", "a", "c"]`. A single pass can use a `dict` to count and a `set` to mark seen items. A standalone hash set does not guarantee presentation order.

### Exercise 16 — Externally Controlled Input Data

A public API receives 100,000 string keys and inserts them into a hash table using `sum(ord(c))%m`.

**Task:** Why is there a performance and operational safety risk? Propose mitigations.

**Guided solution:** Many distinct strings share the same character-code sum, enabling attackers to easily craft colliding keys. With linear buckets, repeated inserts/lookups can degrade to quadratic total comparisons. Use an appropriate collision-resistant hash/policy, cap key count/length, enforce resource quotas, and add request protections.

### Exercise 17 — Hash Join and Output Row Count

Table A has 3 rows with `customer_id="C1"`, and table B has 4 rows with the same key. Perform an inner join on the key.

**Task:** For key C1 alone, how many output row pairs can the join produce? Why does "hash join is always \(O(N+M)\) total time" lack conditions?

**Guided solution:** There are \(3\times4=12\) output pairs for key C1. If output is huge, generating/emitting rows carries cost proportional to output row count. Analysis must add **output cost \(K\)**, e.g., \(O(N+M+K)\) expected in an appropriate hash model when remaining steps have matching cost; never omit \(K\).

### Exercise 18 — Termination of Probing

An open-addressing table has \(m=5\) slots, all occupied. Inserting a new key probes linearly via `(h(k)+i)%5` with no bound on probe steps.

**Task:** What can happen? How should the rule be fixed?

**Guided solution:** The algorithm can cycle through all 5 slots **forever**, never finding a free slot. Cap probes by probe coverage; if no valid slot is found, grow/rehash the table or report full per contract. Also handle tombstones and slot reuse.

## 18. Summary and Checklist

Five most important principles:

1. **Key differs from hash code.** Hashing routes a key to storage/lookup areas, while true key matching requires a consistent equality rule.
2. **Collisions are normal.** Handle them via separate chaining or a valid open-addressing probe rule; never silently overwrite another key.
3. **Fast lookup is conditional.** \(O(1)\) is typically expected/amortized under distribution, load-factor, and key-cost assumptions—not a worst-case bound for every call.
4. **Deletion and expansion are non-trivial.** Tombstones or invariant-safe shifting are needed in open addressing; rehashing preserves mappings when capacity changes.
5. **Use the right structure for the query.** Hash tables excel at exact-match lookup; ordered traversal and range queries may call for other structures.

Checklist when designing or using a hash table:

- [ ] **What is the key?** Are type, valid domain, normalization, and equality rules clear?
- [ ] **Is the hash function compatible with equality?** Does it uphold \(a==b\Rightarrow h(a)==h(b)\)?
- [ ] **Are keys stable while stored?** Avoid mutating fields involved in hash/equality.
- [ ] **Are actual keys retained for comparison?** Never treat equal hash codes as equal keys.
- [ ] **How are collisions resolved?** Chaining, linear probing, or another strategy?
- [ ] **Do all operations preserve invariants?** Insert, update, lookup, delete, re-insert.
- [ ] **Does open-addressing deletion preserve probe chains?** Tombstone differs from EMPTY.
- [ ] **Is there a probing stop condition?** Bound probe steps when full or nearly full.
- [ ] **Is load factor monitored and controlled?** Is there a grow/cleanup policy?
- [ ] **Does rehashing relocate all pairs under the new size?**
- [ ] **Does cost analysis state assumptions?** Expected, worst-case, amortized, long keys, byte size, and memory.
- [ ] **Does the API distinguish missing keys from valid `None`/null values?**
- [ ] **Is input untrusted?** Are protections against hash-flooding and oversized payloads in place?
- [ ] **Are order, ranges, or prefixes needed?** If so, is a standalone hash table adequate?
- [ ] **Have boundary operation sequences been tested?** Collisions, deleting mid-cluster, duplicate updates, resizing, negative keys, empty table.

**Conclusion:** A hash table converts key lookup into computing a location and checking a small set of candidates. Its strength comes from coordinating **the hash function, collision resolution, load factor, equality rules, and table update policies**. Understanding these parts explains why `dict`/`set` can be remarkably fast, while recognizing their limits with long keys, adversarial inputs, ordering needs, or strict per-operation latency constraints. That provides a solid foundation for applying data structures accurately across algorithms, operating systems, networks, databases, and real systems.
