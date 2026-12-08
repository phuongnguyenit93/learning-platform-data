# Extendible Hashing and the Directory of Key Groups

An ordinary **hash table** distributes keys into slots or storage groups using a hash function. As key count grows, the table may need to allocate a larger array and redistribute all data. In systems storing massive numbers of records, especially where each key group resides on a **disk page**, rehashing everything at once can incur heavy I/O.

**Extendible hashing** addresses this by organizing data into **buckets/key groups** and maintaining a **directory** of references to those buckets. When a bucket fills up, the system typically only needs to **split that bucket** and update the relevant directory entries; the directory doubles only when the current depth is insufficient to distinguish the two post-split groups.

This lesson belongs to the **Hash Table Variants** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The goal is to understand key-group organization, invariants of **global depth** and **local depth**, lookup–insert–split–merge workflows, and time, space, and storage access costs. These concepts tie back to arrays, dynamic arrays, linked lists, stacks, queues, sets/maps, trees, heaps, and graphs: choosing a structure depends on **query patterns, data growth, and invariants to preserve**.

## 1. From a Fixed Hash Table to Splittable Key Groups

Suppose a system stores **(key, value)** pairs and wants fast expected-time value lookup by key. A fixed hash table might use:

- **Open addressing:** key–value pairs sit directly in an array of slots, resolving collisions via probe sequences.
- **Separate chaining:** each hash index heads a chain or container holding keys in that bucket.
- **Extendible hashing:** a **directory** points to buckets, where each bucket has a **capacity limit B**; a full bucket can be **split in two** using the next bit of the hash value.

In extendible hashing, the directory does not necessarily store data records itself. It stores **addresses/references to where data resides**:

~~~text
                      DIRECTORY                       BUCKETS
                   (lookup entries)                 (data pages)

                   [ 00 ] ───────────────────────► [K0, K4]
                   [ 01 ] ──────────┐
                   [ 10 ] ───────┐  │               [K2, K6]
                   [ 11 ] ─────┐ │  │
                              │ │  └──────────────► [K1, K3]
                              │ └─────────────────► [K2, K6]
                              └───────────────────► [K1, K3]
~~~

The diagram highlights that **multiple directory entries can point to the same bucket**. Labels K0, K1 are purely illustrative; later we walk through a concrete integer example to see exactly which entries share a group.

**Key insight of the structure:** select buckets using **some bits of the hash code**, without probing across buckets for free space. When splitting, update mappings for keys in the affected bucket rather than immediately relocating records across the entire table.

## 2. Two Depth Levels: Global Depth and Local Depth

Define:

- **h(k):** deterministic hash value of key k, viewed as a bit string.
- **g:** *global depth* — number of bits used to index the directory.
- **d(b):** *local depth* of bucket b — number of bits determining the key group b manages.
- **B:** maximum entry capacity per bucket in the simple model.
- **directory:** array of exactly **2^g entries**, each holding a bucket reference.

In this lesson, we adopt the convention of taking the **g least-significant bits (LSB)** of the hash for directory indexing:

\[
\operatorname{dirIndex}(k)=h(k)\ \&\ (2^g-1).
\]

The **&** operator is bitwise AND; this equals **h(k) mod 2^g** when h(k) is a non-negative integer. Other systems use the **g most-significant bits (MSB)**; either convention is valid provided it is applied **consistently** throughout.

For a bucket b, all keys belonging to b share the **same d(b) lowest bits of their hash**. Directory entries whose indices match on those lowest d bits can point to that same bucket.

Two structural invariants:

\[
0 \le d(b) \le g,
\qquad
|\text{directory}|=2^g.
\]

When references align properly with the bucket's bit prefix/suffix, the number of directory entries pointing to bucket b is:

\[
\operatorname{refs}(b)=2^{g-d(b)}.
\]

For example, if g = 3 and d(b) = 1: that bucket has **4 directory entries pointing to it**. If d(b) = g = 3, the bucket has only **1 directory entry**.

## 3. One Bucket Can Appear Multiple Times in the Directory

Consider g = 3 with an 8-entry directory. Suppose keys are grouped by their **lowest bit**:

~~~text
Directory index (lowest 3 bits)      Bucket

000 ───────────────────────────────► EVEN, d=1
001 ────────────────┐
010 ───────────────► EVEN, d=1
011 ────────────────┤
100 ───────────────► EVEN, d=1
101 ────────────────┤──────────────► ODD, d=1
110 ───────────────► EVEN, d=1
111 ────────────────┘

EVEN receives hashes ending in bit 0.
ODD  receives hashes ending in bit 1.
~~~

Physically there are only **two buckets**, yet the directory has **eight references**. Increasing g does not automatically create 2^g separate buckets. Having **multiple entries alias the same bucket** is what enables local expansion.

### Why Do We Need Local Depth?

Knowing only g = 3 does not tell how finely a single bucket has been split. **Local depth d** indicates:

- How many bits currently distinguish that bucket's keys.
- Which bit (**bit d**, 0-indexed from LSB) to inspect when splitting the bucket.
- Which directory entries must be reassigned to the new bucket.
- Which two buckets can act as **buddies** for merging after deletion.

Do not confuse **local depth** with **the number of stored entries**. A bucket with d = 4 can still be empty; a bucket with d = 1 can already be full.

## 4. Lookup Query: Pick Directory Entry, Then Search Bucket

Under the LSB convention, a **get(k)** lookup typically does:

1. Compute **h(k)**.
2. Extract the **lowest g bits** as **index i**.
3. Access **directory[i]** to obtain the bucket.
4. Search for a **key equal to k** inside that bucket, returning its value or reporting not found.

Pseudocode:

~~~text
find(k):
    i = h(k) & ((1 << global_depth) - 1)
    bucket = directory[i]

    for each (stored_key, value) in bucket:
        if stored_key == k:
            return FOUND(value)

    return NOT_FOUND
~~~

**Important note:** sharing a bucket does not mean keys are equal. Hash bits **narrow down** the search region, while actual key comparison determines whether the target entry is present. Internally, a bucket may use a small array, linked list, or another structure.

If each bucket holds at most **B entries**, linear search inside a bucket costs **O(B)**; when **B is bounded by a constant**, this work is O(1) relative to total dataset size. When buckets are disk pages, an ideal lookup accesses **the directory followed by one bucket page**, provided the directory itself can be accessed efficiently.

## 5. Insertion When Space Remains and When Key Already Exists

The **map** specification requires **each key to have at most one current value**. Thus on inserting **(k, v)**:

- If **k** already exists in the bucket, **update its value** without adding a duplicate or incrementing `size`.
- If k is absent and the bucket has fewer than **B entries**, append the new pair.
- If k is absent and the bucket is **full**, split the bucket or apply a defined overflow policy.

~~~text
Bucket capacity B = 2

Before: bucket X = [(10, "a")]
put(10, "b") -> bucket X = [(10, "b")]   (update, size unchanged)
put(17, "c") -> bucket X has 2 entries   (normal insert)
put(24, "d") -> cannot add 3rd entry before handling overflow
~~~

Being full means **the bucket's entry count equals B**, not **all directory indices are used**. The directory is a routing layer; one bucket can overflow while others still have room.

This gives extendible hashing **localized growth**: handle the full group instead of immediately redistributing every key in the table.

## 6. Splitting a Bucket When Local Depth Is Less Than Global Depth

Suppose a full bucket has **depth d < g**. Because the directory already uses more bits than this bucket, we **do not need to grow the directory** to split it.

Steps:

1. Allocate a **new bucket**.
2. Increment local depth of both the old and new buckets to **d + 1**.
3. Examine directory entries that previously pointed to the old bucket.
4. Entries with **bit d = 0** keep pointing to the 0-branch bucket, while **bit d = 1** entries point to the 1-branch bucket.
5. Redistribute **only the entries from the split bucket** according to the lowest d + 1 bits.
6. Retry inserting the pending key; if a branch is still full because hashes have not separated yet, keep splitting.

For example, with g = 3, bucket ODD has d = 1. Four directory entries 001, 011, 101, 111 point to ODD:

~~~text
Before split:
    directory[001] ─┐
    directory[011] ─┤
    directory[101] ─┤──► ODD, d=1
    directory[111] ─┘

After split on bit 1:
    directory[001] ─┐
    directory[101] ─┴──► ODD-01, d=2

    directory[011] ─┐
    directory[111] ─┴──► ODD-11, d=2

Global depth stays g = 3; directory still has 8 entries.
~~~

In index notation, the least-significant bit is written on the **right**. Indices **001** and **101** share the lowest two bits **01**; indices **011** and **111** share **11**.

**Invariants preserved:** every entry after splitting points to a bucket matching its d-bit suffix; all existing and new keys remain reachable via the same indexing rule.

## 7. When Local Depth Equals Global Depth: Directory Doubling Required

If a full bucket has **d = g**, only **one directory entry** points to it. To split it into two groups by the next bit (bit g), the directory needs one more index bit:

\[
g\leftarrow g+1,\qquad
|\text{new directory}|=2^{g}.
\]

Under **LSB**, doubling the directory duplicates each old entry across the two slots sharing the original lowest g bits:

~~~text
Before: g = 2, directory = [A, B, C, D]

After:  g = 3, directory = [A, B, C, D, A, B, C, D]

New index:        000 001 010 011 100 101 110 111
~~~

This copies **references**, not the actual data records inside buckets A, B, C, D. After doubling, only the entries pointing to the **split bucket** are updated to the two new buckets.

Valid sequence:

1. If **d == g**, double the directory entries and increment g.
2. Split the full bucket, incrementing both branches' local depth from d to d + 1.
3. Redistribute the old bucket's entries using the new bit.
4. Insert the pending entry if room is now available.

**Do not increment g on every insertion.** Growing the directory is needed only when **the bucket being split already uses all g bits**. A bucket with d < g still splits by updating a subset of directory entries.

## 8. Step-by-Step Example: Doubling Then Splitting Without Doubling

To make diagrams easy to verify, choose:

- **Non-negative integer** keys with **h(k) = k** for illustration.
- **B = 2 entries/bucket**.
- **g = 1** initially, with two initial buckets at **d = 1**.
- Directory indexes buckets by **low-order bits**.

**Step A — insert 0, 2:**

~~~text
g=1, B=2
dir[0] ──► EVEN, d=1, items=[0,2]
dir[1] ──► ODD,  d=1, items=[]

EVEN is full.
~~~

**Step B — insert 4, forcing EVEN to split:**

Because **d(EVEN) = g = 1**, double the directory to g = 2, then split EVEN on bit 1:

~~~text
g=2

dir[00] ──► E00, d=2, items=[0,4]
dir[01] ──► ODD, d=1, items=[]
dir[10] ──► E10, d=2, items=[2]
dir[11] ──► ODD, d=1, items=[]

4 has lowest two bits 00, so it goes to E00.
~~~

**Step C — insert 6 and 8:**

Inserting 6 makes E10 become **[2, 6]**. Then inserting 8 hits E00 which holds **[0, 4]** and is full. Since **d(E00) = g = 2**, the directory doubles to g = 3, and E00 splits on bit 2:

~~~text
g=3

000 ──► E000, d=3, items=[0,8]
001 ──► ODD,  d=1, items=[]
010 ──► E10,  d=2, items=[2,6]
011 ──► ODD,  d=1, items=[]
100 ──► E100, d=3, items=[4]
101 ──► ODD,  d=1, items=[]
110 ──► E10,  d=2, items=[2,6]
111 ──► ODD,  d=1, items=[]
~~~

Notice that **E10** has d = 2 and both entries 010 and 110 point to **the same bucket holding [2, 6]**. Similarly, ODD remains a single bucket despite appearing four times in the directory.

**Step D — insert 1, 3, 5:**

Initially ODD accepts 1 and 3, becoming full. Adding 5 finds **d(ODD) = 1 < g = 3**: split ODD on bit 1 **without doubling the directory**.

~~~text
g remains 3:

001 and 101 ──► ODD-01, d=2, items=[1,5]
011 and 111 ──► ODD-11, d=2, items=[3]

Even buckets stay unchanged.
~~~

The example illustrates the two distinct rules:

> **Full bucket with d < g → split bucket, do not grow directory. Full bucket with d = g → double directory then split bucket.**

## 9. Summary Table of Structure After the Insertion Sequence

After inserting **0, 2, 4, 6, 8, 1, 3, 5** in order:

| Directory Index (3 bits) | Referenced Bucket | Local Depth | Keys in Bucket |
| --- | --- | --- | --- |
| 000 | E000 | 3 | 0, 8 |
| 001 | ODD-01 | 2 | 1, 5 |
| 010 | E10 | 2 | 2, 6 |
| 011 | ODD-11 | 2 | 3 |
| 100 | E100 | 3 | 4 |
| 101 | **Same ODD-01** | 2 | **Same bucket** 1, 5 |
| 110 | **Same E10** | 2 | **Same bucket** 2, 6 |
| 111 | **Same ODD-11** | 2 | **Same bucket** 3 |

There are **8 directory entries yet only 5 physical buckets**. Data size is 8 keys; buckets E100 and ODD-11 are under capacity while others are full. This is normal: **a shared g does not mean all buckets share the same local depth or entry count**.

### Verifying Lookup Paths

To look up key 6:

~~~text
h(6) = 6 = ...110 (binary)
g = 3 so dirIndex = 110
directory[110] -> bucket E10
E10 holds [2,6] -> compare key -> found 6.
~~~

To look up 5:

~~~text
h(5) = ...101
directory[101] -> ODD-01
ODD-01 holds [1,5] -> found 5.
~~~

Whether key 5 arrived after or before key 6 does not matter: **insertion order is not lookup storage order**. The map only needs to preserve **exact key–value pairs** and their routing paths.

## 10. General Insertion Algorithm

Pseudocode with capacity limit B:

~~~text
put(k, v):
    repeat:
        i = hash_bits(k, global_depth)
        bucket = directory[i]

        if bucket contains key k:
            update value of k
            return UPDATED

        if bucket.size < B:
            insert (k, v) into bucket
            return INSERTED

        # bucket is full and k is a new key
        if bucket.local_depth == global_depth:
            double_directory()

        split(bucket)
        # After split, retry placing k.
        # A single split might not yet separate colliding hashes.
~~~

**Subtle detail:** one split **does not guarantee** the new key immediately gets room. If all old keys and the new key share the same lowest d + 1 bits, one branch after splitting remains full and must split again. Over a finite-bit hash domain, two distinct keys can even have **identical full hashes**; g cannot simply grow forever.

Production systems need a **depth limit**, *overflow pages*, a hash-replacement policy, or a way to hold multiple identical-hash keys without assuming infinite hash bits.

### Pseudocode for Splitting a Bucket Using LSB

~~~text
split(i):
    old = directory[i]
    d = old.local_depth

    if d == global_depth:
        double_directory()

    new = create_bucket(local_depth=d+1)
    old.local_depth = d+1

    for each directory index j referencing old:
        if bit d of j == 1:
            directory[j] = new

    redistribute all entries from old between old and new
    according to the directory lookup with the new depth
~~~

Only **entries previously referencing `old`** are updated. Updating every entry whose bit d is 1 without checking if it points to `old` would steal pointers belonging to other buckets.

## 11. Educational Python Implementation

To highlight directory aliasing, bucket depth, and splits, the example below uses **non-negative integer keys in 0..2^max_bits − 1** with **h(k) = k**. This is an **academic model**, not a cryptographic hash or general-purpose map for arbitrary key types.

Each bucket is an object holding `local_depth` and a small dict of key–value pairs. The directory stores **references** to those bucket objects; multiple entries can point to the same bucket.

~~~python
class Bucket:
    def __init__(self, local_depth):
        self.local_depth = local_depth
        self.items = {}


class ExtendibleHashMap:
    def __init__(self, bucket_capacity=2, max_bits=8):
        if bucket_capacity < 1 or max_bits < 1:
            raise ValueError("capacity and max_bits must be positive")
        self._bucket_capacity = bucket_capacity
        self._max_bits = max_bits
        self._global_depth = 1
        self._directory = [Bucket(1), Bucket(1)]
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def global_depth(self):
        return self._global_depth

    def _hash(self, key):
        # Restrict domain for the example; do not use Python's hash().
        if type(key) is not int or not (0 <= key < 1 << self._max_bits):
            raise ValueError("Key must be an int in the allowed range")
        return key

    def _index_from_hash(self, hash_value):
        mask = (1 << self._global_depth) - 1
        return hash_value & mask

    def _bucket_for(self, key):
        return self._directory[self._index_from_hash(self._hash(key))]

    def contains(self, key):
        return key in self._bucket_for(key).items

    def get(self, key):
        # Use __getitem__ so missing keys raise KeyError.
        return self._bucket_for(key).items[key]

    def _split(self, directory_index):
        old = self._directory[directory_index]
        d = old.local_depth

        if d == self._global_depth:
            if self._global_depth == self._max_bits:
                raise OverflowError("Out of hash bits to split; overflow handling needed")
            # Under LSB, upper half mirrors references of lower half.
            self._directory = self._directory + self._directory.copy()
            self._global_depth += 1

        new = Bucket(d + 1)
        old.local_depth = d + 1

        # Partition entries CURRENTLY pointing to old by bit d.
        for i, bucket in enumerate(self._directory):
            if bucket is old and ((i >> d) & 1) == 1:
                self._directory[i] = new

        # Redistribute only keys that lived in old.
        saved_items = list(old.items.items())
        old.items.clear()
        for key, value in saved_items:
            target = self._bucket_for(key)
            target.items[key] = value

    def put(self, key, value):
        hash_value = self._hash(key)
        while True:
            i = self._index_from_hash(hash_value)
            bucket = self._directory[i]

            if key in bucket.items:
                bucket.items[key] = value
                return False  # Updated existing key.

            if len(bucket.items) < self._bucket_capacity:
                bucket.items[key] = value
                self._size += 1
                return True   # Inserted new key.

            self._split(i)

    def debug_directory(self):
        # id(bucket) is used only in-process to inspect aliasing.
        return [
            (i, id(bucket), bucket.local_depth,
             sorted(bucket.items.keys()))
            for i, bucket in enumerate(self._directory)
        ]


m = ExtendibleHashMap(bucket_capacity=2, max_bits=8)
for key in [0, 2, 4, 6, 8, 1, 3, 5]:
    assert m.put(key, f"value-{key}")

assert len(m) == 8
assert m.global_depth == 3
for key in [0, 2, 4, 6, 8, 1, 3, 5]:
    assert m.get(key) == f"value-{key}"

assert not m.put(5, "updated")
assert len(m) == 8
assert m.get(5) == "updated"

directory_view = m.debug_directory()
assert len(directory_view) == 8
assert directory_view[1][1] == directory_view[5][1]
assert directory_view[2][1] == directory_view[6][1]
assert directory_view[3][1] == directory_view[7][1]
~~~

### Interpreting Alias Output Properly

In **debug_directory**, **id(bucket)** is an in-memory object identifier for this run, not a disk address and not a user key. When two entries share the same **id(bucket)**, they hold references to **the exact same bucket**, not two separate data copies.

Mutating a bucket's `items` dictionary is visible through every directory entry pointing to it. That is why doubling the directory only copies **pointers/references**, without duplicating full buckets.

**Intentional limitations of the example:** no delete/merge support in this class; no negative keys, strings, or general hashes; no transactions, concurrency, disk pages, or persistence. Later sections present delete/merge rules and invariant testing.

## 12. Deletion, Bucket Merging, and Directory Shrinking

**Deleting a key** in extendible hashing starts just like deleting from an ordinary bucket:

1. Compute the directory index from the hash.
2. Fetch the bucket containing the key if present.
3. Remove `(key, value)` from the bucket.
4. Decrement the live count; other keys remain untouched.

If a bucket becomes sparse, we **can** consider merging it with its **buddy** bucket. Merging is not strictly required for correctness on every deletion; an implementation may defer cleanup.

### Identifying Buddies via Local Depth

Two buckets can be buddies under a simple rule if:

- They are **distinct objects** sharing the **same local depth d > 0**.
- They differ in **bit d − 1**, yet match on the **other d − 1 low bits**.
- The combined number of key–value pairs in both buckets **does not exceed B**.

To find the directory entry representing the opposite side of the bucket at index `i`:

\[
\operatorname{buddyIndex}=i\ \mathbin{\mathrm{XOR}}\ 2^{d-1}.
\]

The XOR flips the bit distinguishing the two groups. You must use **the bucket's d**, **not automatically the directory's g**; when d < g, a bucket has multiple aliased entries.

~~~text
Before merge (g = 3):

000 ──► E000, d=3, items=[0]       (8 was deleted)
100 ──► E100, d=3, items=[4]

Both buckets differ only at bit 2.
Total items = 1 + 1 = 2 ≤ B.

After merge:

000 ──┐
      ├──► E00, d=2, items=[0,4]
100 ──┘
~~~

When merging:

1. Pick one bucket to survive and move live entries from its buddy into it.
2. Set **local depth of the surviving bucket = d − 1**.
3. Update **every directory entry** that pointed to the retired bucket to point to the surviving bucket.
4. Free/reclaim the retired bucket per system memory/storage management.
5. If the merged bucket now forms an eligible buddy pair with another bucket, merging can cascade.

**Never merge two buckets merely because they have few items or sit near each other on disk.** Merging buckets with incompatible local depths lets a directory index point to keys lacking the same d bits, breaking lookup invariants.

### When Can Global Depth Shrink?

After merges, it may happen that **no bucket still has local depth equal to g**. Under LSB, this means **the first half and second half of the directory point pairwise to identical buckets**:

~~~text
Before shrink, g = 3:
    directory = [A, B, C, D, A, B, C, D]

After shrink, g = 2:
    directory = [A, B, C, D]
~~~

To shrink by **one level**, the exact condition is:

\[
\forall i\in[0,2^{g-1}):\quad
directory[i]\text{ and }directory[i+2^{g-1}]
\text{ point to the same bucket}.
\]

You cannot reduce g merely because **few live keys remain**; directory entries must be compatible for merging. A table with little data whose keys still require many bits to separate hashes may not shrink immediately without changing organization.

### Returning to Section 8's Example

After the insertions, bucket E000 holds `[0, 8]`, E100 holds `[4]`, and g = 3. Delete 8:

~~~text
E000 has [0], E100 has [4]
  → merge E000 with E100 since both have d=3 and total 2 items
  → bucket E00 d=2 holds [0,4]

After merge, all remaining buckets have local depth ≤ 2.
  → both halves of directory match pairwise
  → shrink g from 3 down to 2.
~~~

If we then delete 5 from ODD-01 `[1, 5]`, it drops to `[1]` and can merge with ODD-11 `[3]` into ODD `d = 1` holding `[1, 3]`. However, the two even buckets E00 `[0, 4]` and E10 `[2, 6]` still have `d = 2` and total items exceeding B, so **g stays 2**.

## 13. Adding Delete/Merge to the Demo Code

Below is a **subclass extending** `ExtendibleHashMap` from Section 11. It implements buddy merging when combined entries fit in B and directory shrinking when half-pairs match.

~~~python
class ExtendibleHashMapWithDelete(ExtendibleHashMap):
    def delete(self, key):
        i = self._index_from_hash(self._hash(key))
        bucket = self._directory[i]
        if key not in bucket.items:
            return False

        del bucket.items[key]
        self._size -= 1
        self._merge_from_index(i)
        self._shrink_directory()
        return True

    def _merge_from_index(self, i):
        while True:
            bucket = self._directory[i]
            d = bucket.local_depth
            if d == 0:
                return

            buddy_i = i ^ (1 << (d - 1))
            buddy = self._directory[buddy_i]

            if buddy is bucket or buddy.local_depth != d:
                return
            if (len(bucket.items) + len(buddy.items)
                    > self._bucket_capacity):
                return

            # Keep the bucket on the branch with bit d-1 == 0.
            if i & (1 << (d - 1)):
                keep, remove = buddy, bucket
                i = buddy_i
            else:
                keep, remove = bucket, buddy

            keep.items.update(remove.items)
            keep.local_depth = d - 1

            for pos, ref in enumerate(self._directory):
                if ref is remove:
                    self._directory[pos] = keep
            # Loop to try cascading merge at depth d-1.

    def _shrink_directory(self):
        while self._global_depth > 0:
            half = len(self._directory) // 2
            same_pairs = all(
                self._directory[i] is self._directory[i + half]
                for i in range(half)
            )
            if not same_pairs:
                break
            self._directory = self._directory[:half]
            self._global_depth -= 1


m = ExtendibleHashMapWithDelete(bucket_capacity=2, max_bits=8)
for key in [0, 2, 4, 6, 8, 1, 3, 5]:
    m.put(key, f"value-{key}")

assert m.global_depth == 3
assert m.delete(8)
assert m.global_depth == 2
assert len(m) == 7
assert m.get(4) == "value-4"
assert not m.contains(8)

assert m.delete(5)
assert m.global_depth == 2
assert m.get(1) == "value-1"
assert m.get(3) == "value-3"
assert not m.delete(5)  # Delete a non-existent key.
~~~

**Why update every entry pointing to the buddy?** When local depth is less than g, a bucket has multiple aliases. Updating only one entry leaves dangling pointers to the retired bucket, sending some hashes to a stale location.

**Performance limitation of the demo:** scanning the entire directory during split/merge and comparing pairs during shrink takes **O(2^g)** on those operations. Production storage systems organize and update directories more efficiently, or throttle merges to balance I/O. Never treat this academic code as proof that **every deletion is O(1) worst-case**.

## 14. Proving Directory and Bucket Invariants

A correct implementation maintains all of these invariants simultaneously:

1. **Directory size:** **len(directory) = 2^g**.
2. **Depths:** every bucket b has **0 ≤ d(b) ≤ g**.
3. **Valid aliasing:** directory indices referencing b share the same **d(b) lowest bits**, and there are exactly **2^(g − d(b))** such entries.
4. **Correct lookup path:** for every key k in bucket b, **directory[h(k) & (2^g − 1)] is b**.
5. **Capacity:** every bucket holds **at most B distinct keys** in an overflow-free model.
6. **Key set:** every live valid key appears exactly once, and the sum of entries across distinct buckets equals **size**.

### Initialization

With g = 1 and two buckets at d = 1, the directory has two entries. Each bucket has one alias, zero keys, and all invariants hold.

### Insertion Without Splitting

Locate the bucket from the hash, check for duplicate keys, and insert if room remains. Lookup paths do not change; entry count rises by one and remains ≤ B.

### Bucket Split

Before splitting, all keys in the old bucket share the lowest d bits. Splitting on **bit d** yields two buckets of depth d + 1. Aliases are updated based on that exact bit. Thus every key retains a valid directory path to its branch, and all other buckets remain untouched. If one branch is still full upon retrying the new key, keep splitting until space opens or the hash bit limit is reached.

### Buddy Merge

Two buckets share d bits differing only at bit d − 1, so their keys share the lowest d − 1 bits. Consolidating them into a depth-(d − 1) bucket preserves lookup paths for both groups. Updating all aliases doubles the reference count; the sum-of-entries ≤ B check preserves the capacity invariant.

### Directory Shrink

If every pair of entries across both halves points to the same bucket, dropping the upper half removes only **redundant aliases**. Because no bucket requires bit g − 1 to distinguish keys, every key remains reachable after decrementing g by one.

These arguments assume **stable hash functions and equality**. If a program mutates a key's hash or changes equality definitions between operations, lookup invariants break.

## 15. Time, Space, and I/O Costs

Let **n** be live keys, **B** be maximum entries per bucket, **g** be global depth, and **b** be distinct physical buckets. Let **m = 2^g** be directory entries.

| Operation | Work | Notable Cost |
| --- | --- | --- |
| **get(k)** | Compute hash, index directory, search bucket | O(1 + B) under linear bucket scan; regarded as O(1) expected when B is fixed |
| **put updating existing key** | Like get then replace value | O(1 + B) under above model |
| **put into non-full bucket** | Locate bucket and append entry | O(1 + B) under above model |
| **split a bucket** | Partition up to B entries and update aliases | O(B + entries updated), up to O(B + 2^g) when scanning whole directory |
| **double directory** | Copy 2^g references | O(2^g) time and new reference array |
| **delete without merge** | Find and remove entry from bucket | O(1 + B) under bucket model |
| **delete with merge** | Delete then possibly cascade merges | Depends on cascade depth and directory update cost |
| **shrink directory** | Check alias pairs and decrement g | Can be O(2^g) in the demo implementation |

**Memory:**

- Directory holds **2^g references**: **O(2^g)**.
- Buckets occupy **b pages/blocks** of capacity B: data storage is roughly **O(bB)** slots, plus metadata.
- Total live data is **n key–value pairs**; **bB can exceed n** due to partially filled buckets.
- During directory doubling or splits, temporary extra directory/bucket space may be needed.

### Why Should We Not Say "Every Operation Is Always O(1)"?

Even with well-distributed hashes and small B, **splitting or doubling the directory** costs significantly more than a single lookup. A sequence of keys sharing many hash bits can trigger cascading splits, and if g grows large, the directory can become huge relative to key count.

Broadly, extendible hashing targets **efficient lookup and localized growth**, yet real performance depends on hash distribution, bucket size, directory layout, split/merge policy, and whether the directory fits in RAM. You cannot claim strict O(1) per operation or O(n) total space while ignoring distribution assumptions.

### When Buckets Are Disk Pages

A common design treats each bucket as a **storage page**. If the directory sits in RAM, a lookup path looks like:

~~~text
hash(key)
   │
   ▼
directory index (in RAM)
   │
   ▼
bucket page address
   │
   ▼
read page -> find exact key -> retrieve record/value
~~~

Lookups aim for a **small number of page reads**, especially when data does not fit in memory. On a split, typically **only the affected bucket** needs rewriting alongside updated directory metadata. Still, if the directory itself lives on disk or requires updating many entries, splits can still cost substantial I/O; never promise "always exactly one disk read" in every scenario.

## 16. Comparing Extendible Hashing with Alternatives

| Option | How It Grows | Main Cost | When Suitable |
| --- | --- | --- | --- |
| **Fixed-array hash table + resize** | Allocate larger array and re-insert all entries | One resize can scan the entire dataset | High-speed in-RAM maps with amortized resizing |
| **Extendible hashing** | Split full buckets, occasionally double directory | Directory can grow large; splits and alias updates | Paged/grouped data wanting localized growth |
| **Linear hashing** | Maintain hash level and advancing **split pointer**, splitting buckets in fixed order | Overflow buckets and split order, often no 2^g directory | Sequential growth without directory doubling |
| **Separate chaining** | Buckets hold chains/arrays of entries; custom resize | Collisions can lengthen chains/buckets | Simple in-memory hash maps with easy deletion |
| **Open addressing** | Probe slots in one array, occasional resize | Clustering, tombstones, or shifting on delete | Compact contiguous RAM storage |
| **B-tree / B+ tree** | Split pages by key order | Ordered traversal, node/page metadata | Range queries, sorting, ordered keys needed |

### Extendible Hashing vs. Linear Hashing

**Extendible hashing** uses a **directory indexed by hash bits**. Whichever bucket overflows is the one that splits, and the directory occasionally doubles.

**Linear hashing** typically uses a **current hash level** plus a **pointer to the next bucket to split**. It grows gradually in sequence and usually avoids maintaining a 2^g-entry directory. Both are **dynamic hashing** schemes, yet differ in how buckets are selected and when splits happen.

### Hashing and Trees Serve Different Goals

If you need exact **key → value** lookups, hashing excels. If the application needs **ordered key scans**, **predecessor/successor queries**, or **range queries [a, b]**, balanced trees or B+ trees fit better. Extendible hashing's directory orders buckets by **hash bits**, not by semantic key order.

## 17. Limitations and Difficult Cases

### Hash Fails to Separate Keys

Suppose two distinct keys **x and y** satisfy **h(x) = h(y)** across all available bits. Raising local/global depth will **never** place them into separate buckets. If more than B distinct keys share one hash, the capacity invariant cannot be met through splitting alone.

A clear fallback is required: **overflow buckets**, auxiliary sub-structures inside a bucket, a better hash strategy, or raising an error per contract. Section 11's Python example uses key domain `0..2^max_bits − 1` with identity hashing so distinct keys cannot share full hashes, yet still enforces `max_bits` and raises `OverflowError` if bits run out.

### Skewed Hash Distribution

If keys commonly share many low-order bits, the LSB scheme may push g up repeatedly for a single bucket. Never use a hash with poorly mixed low bits—such as raw IDs that are all large multiples of 2—without evaluating bit mixing.

### Mutable Keys

Mutating a field participating in hash/equality after `put` can make `get` visit the wrong bucket. Require immutable keys or provide a **remove-old then insert-new** update API with proper synchronization.

### Uneven Record or Payload Sizes

The **B entries/bucket** model assumes roughly uniform record sizes. For disk pages bounded by **bytes**, a bucket can fill before holding B entries if records are large. Splits must then trigger by **actual byte capacity**, or values can be stored out-of-line on external pages with keys/pointers in the bucket.

### Large Directory Growth

A directory holds **2^g entries**. Increasing g from 20 to 21 jumps from **1,048,576 to 2,097,152** references even if only one bucket needed an extra bit. Some systems use **multi-level directories, page tables, or hierarchical structures** to avoid holding all entries in one contiguous RAM array, at the cost of extra metadata lookups.

### Heavy Deletions Do Not Automatically Shrink Storage

Buckets can remain sparse if merges are skipped; the directory can stay large even after live data shrinks. Merging must satisfy buddy and capacity rules. If reclaiming RAM or disk is a goal, implement a maintenance/compaction policy rather than merely decrementing `size`.

## 18. Concurrency, Persistence, and Consistency

In real systems, splitting is more than mutating Python objects. When directories and buckets are shared across threads or persisted on disk, ensure **no query ever observes a half-old, half-new path** that loses a key.

Split race example:

~~~text
Old state:
    directory[i] -> old bucket holding key K

New state:
    directory[i0] -> bucket 0
    directory[i1] -> bucket 1

If K moves to the new bucket before publishing the new directory,
a concurrent lookup following the old path might miss K.
If the new directory is published before entries finish moving,
a lookup might inspect the new bucket before K arrives.
~~~

Architectural solutions:

- **Locking/latching buckets and directory** during structural changes, following strict lock ordering to prevent deadlocks.
- **Metadata copy-on-write and atomic cutover**: prepare new directory/buckets and publish the new version consistently.
- **Write-ahead logging (WAL)** or transactions for durable storage, enabling recovery if a crash hits mid-split/merge.
- **Old-page lifetime protection** so concurrent queries still reading an old directory version do not read reclaimed memory.
- **Cross-restart stable hashing** when directories and buckets are persisted; never rely implicitly on process-randomized runtime hashes.

None of these arise automatically from the directory index formula. **Extendible hashing is a key-organization structure**, while concurrency, distribution, and crash recovery are separate engineering layers.

## 19. Testing Structure and Edge Cases

For an academic implementation, testing should verify more than `get` outputs. Check **depths, aliases, entry counts, and reachability of every key** across splits and merges.

### Invariant Checker for Section 11's Python Class

~~~python
def assert_structure_ok(table):
    directory = table._directory
    g = table._global_depth
    assert len(directory) == 1 << g
    assert 0 <= g <= table._max_bits

    # Use id to count each physical bucket once.
    buckets = {id(b): b for b in directory}
    assert table._size == sum(
        len(b.items) for b in buckets.values()
    )

    for b in buckets.values():
        assert 0 <= b.local_depth <= g
        assert len(b.items) <= table._bucket_capacity

        indices = [
            i for i, ref in enumerate(directory) if ref is b
        ]
        assert len(indices) == 1 << (g - b.local_depth)

        mask = (1 << b.local_depth) - 1
        assert len({i & mask for i in indices}) == 1

        for key, value in b.items.items():
            assert table._bucket_for(key) is b
            assert table.get(key) == value


t = ExtendibleHashMapWithDelete(bucket_capacity=2)
keys = [0, 2, 4, 6, 8, 1, 3, 5]

for key in keys:
    t.put(key, f"v{key}")
    assert_structure_ok(t)

for key in [8, 5, 0, 1, 2, 3, 4, 6]:
    assert t.delete(key)
    assert not t.contains(key)
    assert_structure_ok(t)

assert len(t) == 0
assert t.global_depth == 0  # Can merge down to a single bucket.
t.put(7, "new")
assert t.get(7) == "new"
assert_structure_ok(t)
~~~

### Important Test Cases

| Scenario | What Must Be Verified |
| --- | --- |
| **Bucket reaches exact capacity B** | Inserting the B-th entry succeeds without splitting if not full beforehand. |
| **Full bucket with d = g** | Directory doubles, then bucket splits on the new bit. |
| **Full bucket with d < g** | Only the bucket splits; global depth stays unchanged. |
| **Aliased entries** | Multiple directory slots genuinely reference the same bucket, not separate copies. |
| **Inserting existing key** | Updates value, `size` does not increment, no pointless split. |
| **Deleting absent key** | Returns False or raises per contract without mutating state. |
| **Valid buddy merge** | No key lost, local depth decrements, all aliases updated cleanly. |
| **Buddy too full or different depth** | Does not merge; all keys remain searchable. |
| **Directory shrink** | Shrinks only when all corresponding half-pairs point to the same bucket. |
| **Delete all then re-insert** | `size` returns to 0, no stale paths remain, growth resumes cleanly. |
| **Many keys sharing identical hashes** | Does not infinite-loop splits; triggers overflow policy or bit cap. |

### Reference Model for Catching Logic Bugs

When running randomized tests, maintain a standard Python **`dict`** in parallel. After every `put`/`delete`, compare key counts and every stored pair:

~~~python
table = ExtendibleHashMapWithDelete(bucket_capacity=3)
reference = {}

ops = [
    ("put", 0, "A"),
    ("put", 8, "B"),
    ("put", 16, "C"),
    ("put", 24, "D"),
    ("put", 8, "updated"),
    ("delete", 16),
    ("put", 1, "E"),
    ("delete", 0),
    ("put", 32, "F"),
]

for op in ops:
    if op[0] == "put":
        _, key, value = op
        table.put(key, value)
        reference[key] = value
    else:
        _, key = op
        assert table.delete(key) == (key in reference)
        reference.pop(key, None)

    assert len(table) == len(reference)
    assert_structure_ok(table)
    for key, value in reference.items():
        assert table.contains(key)
        assert table.get(key) == value
~~~

Using a standard dict as the ground truth verifies **map semantics**, while **assert_structure_ok** checks internal structural invariants hidden from callers.

## 20. Selection Process and Self-Check Questions

When considering extendible hashing for a new problem:

1. **Define operation workload:** mostly exact key lookups, or ordered/range scans? Hashing is not the default choice for range queries.
2. **Define storage unit:** is each bucket a small in-RAM array or a disk page? Is capacity counted in entries or bytes?
3. **Choose the hash function:** are indexed bits well-distributed and persistent? LSB or MSB?
4. **Fix directory and depths:** g, local depth, aliasing rules, and hash bit limit.
5. **Write invariants:** directory has 2^g entries; bucket alias count is 2^(g − d); every key sits in its routed bucket; capacity is not exceeded without overflow handling.
6. **Design insertion:** check/update duplicates first; split full buckets; double directory only when d = g.
7. **Design deletion:** remove from bucket, optionally merge buddies, and shrink directory when all paired aliases match.
8. **Analyze costs:** in-bucket lookup, split data movement, directory entry count, I/O, and skewed-hash edge cases.
9. **Define safe operations:** synchronization during splits/merges, durability, crash recovery, memory reclamation, and benchmarking on real workloads.

### Self-Check Questions

1. If a directory has g = 4, how many entries does it have? How many entries point to a bucket with d = 2?
2. Under LSB and g = 3, which directory index routes a key with h(k) = 13 (binary 1101)?
3. Why must **8 directory entries** not be interpreted as **8 distinct data buckets**?
4. When a bucket is full with **d = 1, g = 3**, does the directory need to double? Which bit is inspected to split?
5. When a bucket is full with **d = g = 3**, what is the order of directory doubling and splitting?
6. After inserting 0, 2, 4, 6, 8 with B = 2 and initial g = 1, why does g become 3?
7. In the example, why does inserting 1, 3, 5 split only the ODD group without increasing g?
8. After deleting 8, what conditions allow merging bucket `[0]` with bucket `[4]`? Why can the directory shrink?
9. If two distinct keys have **identical full hashes**, can raising global depth alone resolve their collision?
10. Why can lookup cost stay near O(1) in a small-bucket model while a single split/doubling is not O(1)?
11. How does extendible hashing differ from linear hashing in the role of a directory and how split targets are chosen?
12. Why must a persistent storage system keep its hash function stable across restarts or store enough metadata to remap keys?

**Takeaway:** **Extendible hashing** uses a **directory of 2^g references** to locate **key-holding buckets**. **Global depth g** tracks index bits, and **local depth d** tracks bits distinguishing each bucket; multiple directory entries can alias one bucket. When a bucket fills, **d < g splits in place**, while **d = g doubles the directory first and then splits**. After deletion, compatible **same-depth buddies** can merge when space permits, and the directory shrinks when paired halves match. A sound design preserves lookup paths, reference counts, bucket capacities, and key contracts, while weighing **directory cost, split cost, I/O, and hash-bit distribution** rather than looking solely at average lookup speed.
