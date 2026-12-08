# Linear Probing and Clustering

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time and memory complexity to choose the right structure for each problem.  
> **Chapter:** Hash Tables

## Learning objectives

After this lesson, you will be able to:

1. Describe **linear probing** in a hash table using **open addressing** when multiple keys compete for the same slot.
2. Compute **probe sequences** accurately with wrap-around modulo arithmetic and trace **insertion, lookup, update, and deletion**.
3. Explain **primary clustering**: why contiguous runs of occupied slots grow longer and slow operations down.
4. Distinguish the three states **EMPTY / OCCUPIED / DELETED**, prove why search cannot stop at a deleted slot, and avoid inserting duplicate keys.
5. Analyze the impact of **load factor**, **rehashing**, probe termination conditions, and **average vs. worst-case** cost.
6. Implement an illustrative hash table in Python, verify invariants, compare with chaining, quadratic probing, and double hashing, and choose the right approach.

## 1. Scenario: when keys want the same slot

Suppose an application manages product codes in a table of **11 slots**, numbered **0 through 10**. We use an illustrative hash function:

~~~text
h(k) = k mod 11
~~~

Integer keys 15, 26, and 37 all share the same initial position:

~~~text
15 mod 11 = 4
26 mod 11 = 4
37 mod 11 = 4
~~~

Once 15 is inserted at slot 4, that slot is occupied. Key 26 cannot sit simultaneously in slot 4 if each slot holds one record. This is a **hash collision**.

One way to resolve collisions is **linear probing**: if the intended slot already holds another key, try the **next slot**; if that slot is busy too, keep going; upon reaching the end of the table, **wrap around to the start**.

~~~text
Insert 15: try 4 -> slot 4 empty -> place 15 at 4

Insert 26: try 4 -> already holds 15
           try 5 -> empty -> place 26 at 5

Insert 37: try 4 -> already holds 15
           try 5 -> already holds 26
           try 6 -> empty -> place 37 at 6

Index:  0  1  2  3  4   5   6   7   8   9  10
Slot:   .  .  .  .  15  26  37  .   .   .   .
~~~

That is the direct idea of linear probing. Yet as neighboring slots fill up, later keys have to walk across **an entire contiguous stretch**. That phenomenon is the core of this lesson.

## 2. Open-addressing hash table model

A **hash table** uses a hash function to locate where to store or find a key. With **open addressing**, records are kept right inside the table's slots; collisions are handled by probing other slots in the **same slot array**.

Let:

- **m:** Number of slots in the table, also called capacity.
- **n:** Number of live keys stored, with **0 ≤ n ≤ m**.
- **k:** Key to process.
- **h(k):** Initial position or **home slot/home bucket**, in **0..m−1**.
- **i:** Probe step offset from the home slot, starting at 0.

With linear probing, the sequence of positions is:

~~~text
p(k, i) = (h(k) + i) mod m,  i = 0, 1, ..., m - 1
~~~

Thus, a key with home slot = 9 in an 11-slot table visits:

~~~text
i:             0   1   2   3   4   ...
p(k, i):       9  10   0   1   2   ...
~~~

**Modulo m** guarantees **wrap-around** probing without going out of bounds. Within at most **m** steps, for m > 0, the sequence **h(k), h(k)+1, ...** mod m visits every index once.

### Three states of a slot

To support **deletion** without breaking search, each slot must be understood as one of these states:

| State | Meaning | Search encountering this slot |
| --- | --- | --- |
| **EMPTY** | No record on a probe chain has used this slot since initial build/last relevant rehash | Can conclude key is absent and stop |
| **OCCUPIED** | Holds a key and its value | Compare key; match means found, mismatch means continue |
| **DELETED / tombstone** | Used to hold a record that was deleted | **Must not stop**, must probe onward |

**EMPTY does not mean DELETED.** They play different roles in search and insertion algorithms.

In an implementation supporting only insertion/lookup with **no deletion**, two states EMPTY/OCCUPIED suffice. When deletion is present, probe sequences must be preserved using tombstones, valid cluster re-compaction, or an equivalent strategy.

## 3. Rules for insertion, lookup, update, and deletion

### 3.1. Inserting a new key

Starting from **h(k)**, inspect slots in linear order:

1. If you see **OCCUPIED with matching key k**, update the value per map contract; **do not add a duplicate record**.
2. If you see **OCCUPIED with a different key**, advance to the next slot.
3. If you see **DELETED**, remember the first reusable tombstone slot, yet **keep searching** because key k may still exist further along.
4. When hitting **EMPTY**, we know key k does not exist on the valid probe path; if a tombstone was seen, reuse the first tombstone, otherwise use EMPTY.
5. If **m slots** have been checked, the table has no EMPTY slots left; you can use a saved tombstone, or must expand/rehash if no space remains.

The difference from "insert at the first free spot" lies in **DELETED**: inserting immediately into the first tombstone can create **two records with the same key** if an existing record for that key sits further down.

### 3.2. Looking up a key

~~~text
find(k):
    for i = 0 .. m-1:
        j = (h(k) + i) mod m
        if table[j] == EMPTY:
            return NOT_FOUND
        if table[j] == DELETED:
            continue
        if table[j].key == k:
            return table[j].value
    return NOT_FOUND
~~~

Why can we stop upon seeing **EMPTY**? If k was inserted from the same home slot and nothing broke the invariant, insertion **could not have skipped an EMPTY slot on the way and placed k beyond it**. Therefore, EMPTY is safe proof that the target key is absent.

**Yet we cannot stop at DELETED**, because an earlier record once filled that slot and forced another key further down. Deleting that earlier record does not make the later key disappear.

### 3.3. Updating an existing key

For a map, if k already exists, **put(k, new_value)** replaces that record's **value**. This does not create a second key and does not increment n.

~~~text
put(26, "old")
put(26, "new")

Count of key 26 in table = 1.
Associated value = "new".
~~~

### 3.4. Deleting a key

Basic procedure with tombstones:

1. Find the slot containing the key.
2. If not found, report absence per API contract.
3. Mark the slot **DELETED**, do not turn it into EMPTY.
4. Decrement live key count **n** by 1.

This deletion avoids immediately shifting other elements, yet leaves behind a tombstone. Over time, many tombstones slow down probing and require a **rehash**.

## 4. Detailed example: how a contiguous cluster forms

Consider again a table with **m = 11**, using **h(k) = k mod 11**, initially all EMPTY. Insert in order:

~~~text
15, 26, 37, 16, 27, 17
~~~

| Insert | Key | Home slot h(k) | Slots probed | Slot assigned |
| ---: | ---: | ---: | --- | ---: |
| 1 | 15 | 4 | 4 | 4 |
| 2 | 26 | 4 | 4 → 5 | 5 |
| 3 | 37 | 4 | 4 → 5 → 6 | 6 |
| 4 | 16 | 5 | 5 → 6 → 7 | 7 |
| 5 | 27 | 5 | 5 → 6 → 7 → 8 | 8 |
| 6 | 17 | 6 | 6 → 7 → 8 → 9 | 9 |

State:

~~~text
Index:   0    1    2    3    4    5    6    7    8    9   10
         ----------------------------------------------------
Slot:   [.]  [.]  [.]  [.] [15] [26] [37] [16] [27] [17] [.]
                             |-----------------------|
                                 contiguous cluster

Home:
15,26,37 -> 4
16,27    -> 5
17       -> 6
~~~

Even though the three groups of keys had distinct home slots **4, 5, 6**, all ended up inside **one long cluster from 4 through 9**.

### Looking up an existing key

To find key **27**:

~~~text
h(27) = 5
Probes: 5 (26), 6 (37), 7 (16), 8 (27)
=> found after 4 slots.
~~~

To find key **15**:

~~~text
h(15) = 4
Probes: 4 (15)
=> found after 1 slot.
~~~

Two keys in the same table can have **vastly different lookup costs**, even though both are plain lookups.

### Looking up an absent key

To look up **38** before inserting it:

~~~text
h(38) = 5
5: 26
6: 37
7: 16
8: 27
9: 17
10: EMPTY -> stop, not found
~~~

We had to visit **6 slots** even though the table held only **6/11 keys**. This directly shows the cost caused by contiguous clusters.

## 5. Primary clustering

**Primary clustering** is the tendency of occupied slots to form **contiguous runs**, and further insertions cause those runs to **grow and even merge together**.

### How it develops

With linear probing:

1. A key hashes into an occupied slot and is pushed to the next free slot.
2. A contiguous run of occupied slots forces **any key whose home slot falls inside that run** to step through the remainder of the run to find an open slot.
3. The newly inserted key lands **right after the end of the run**, lengthening it.
4. When two runs draw near and the empty slot between them fills, they **merge into one large run**.

~~~text
Initially:
    [X][X][.] [Y][Y][.]
      cluster 1  cluster 2

Insert key with home inside cluster 1:
    [X][X][Z][Y][Y][.]
      \--------------/
       new longer cluster
~~~

A long cluster attracts **more home slots** than a short cluster: the more starting hash positions fall inside the run, the more keys "slide" past it. This is the **self-reinforcing mechanism** of primary clustering.

### Why is it called "primary"?

With linear probing, **keys with different home slots** readily merge into one contiguous cluster. By contrast, **secondary clustering** refers to keys sharing the **same home slot** following the same probe sequence, such as in some forms of quadratic probing.

Distinction:

| Phenomenon | Typical cause | Can keys with different home slots join the same cluster? |
| --- | --- | --- |
| **Primary clustering** | Contiguous busy slots link probe paths into runs | **Yes**, characteristic of linear probing |
| **Secondary clustering** | Keys with the same home slot share a probe sequence | Focuses on keys with the **same** home slot |

Actual cluster lengths in practice also depend on hash distribution, load ratio, insertion/deletion patterns, and table rebuild policies.

## 6. Load factor α and number of probes

Let **n** be the count of live records and **m** the slot count:

~~~text
α = n / m,  0 <= α <= 1
~~~

**α = 0.5** means half the slots hold live keys; **α = 0.9** means the table is nearly full. As α rises, the probability of hitting a busy slot grows, clusters typically lengthen, and search/insert costs increase.

With linear probing, keeping **α low enough** is a crucial defense against clusters. No single threshold is optimal for every program; many implementations use a threshold around **0.5–0.8** before growing capacity/rehashing depending on goals.

### A classic estimation model

In an analytical model of linear probing with near-uniform hash positions, **no tombstones**, and standard randomization assumptions, expected probes are commonly approximated by:

~~~text
SUCCESSFUL lookup:
    E[probes] ≈ 1/2 * (1 + 1/(1-α))

UNSUCCESSFUL lookup:
    E[probes] ≈ 1/2 * (1 + 1/(1-α)^2)
~~~

These are **estimates under hash-distribution assumptions**, not guarantees for every table or key set. As α approaches 1, the denominator for unsuccessful lookups is **squared**, showing that checking absent keys can become especially expensive.

| α (no tombstones) | Approx. probes on hit | Approx. probes on miss |
| ---: | ---: | ---: |
| 0.50 | 1.5 | 2.5 |
| 0.75 | 2.5 | 8.5 |
| 0.90 | 5.5 | 50.5 |

**Do not interpret this table as a benchmark of any specific Python dict, Java HashMap, or library.** Many libraries use variants beyond pure linear probing, employ different rehashing policies, or use specialized cluster-avoidance designs.

### When the table is full

If **n = m** and there are no tombstones, inserting a new key cannot find an EMPTY slot. If code just loops "try next slot" without bounding probe attempts, it can **loop forever**.

A safe implementation must **cap probes at m steps**, or **guarantee at least one EMPTY slot remains** by expanding the table before crossing an overload threshold. In practice, **early rehashing** is usually chosen.

## 7. Accurate search when indices wrap around

Given **m = 7** and h(k) = 6, the valid probe sequence is:

~~~text
6 -> 0 -> 1 -> 2 -> 3 -> 4 -> 5
~~~

The code must not access **table[7]** since that is out of bounds. Modulo m keeps indices valid while ensuring all m slots are covered after m attempts.

### Search pseudocode

~~~text
search(key):
    start = hash(key) mod m

    for step in 0 .. m-1:
        index = (start + step) mod m
        slot = table[index]

        if slot == EMPTY:
            return NOT_FOUND

        if slot == DELETED:
            continue

        if slot.key == key:
            return FOUND(slot.value)

    return NOT_FOUND
~~~

**Right index and right stopping condition are two independent parts of correctness.** Using modulo while stopping at tombstones is still wrong; failing to stop at EMPTY hurts search efficiency.

### Why not compare keys using hash positions?

Two keys with the same h(k) **are not necessarily equal**. The table needs **key equality** at OCCUPIED slots:

~~~text
h(15) == h(26) == 4
yet 15 != 26
~~~

A valid hash map requires: if two keys are considered **equal**, they must produce the same hash value (per system contract). The converse **does not hold**: equal hashes do not prove equal keys.

## 8. Deletion: why can't a slot just become EMPTY?

Consider the table from Section 4:

~~~text
index:   4    5    6    7    8    9
        [15] [26] [37] [16] [27] [17]
~~~

Delete key **26** at slot 5.

### Wrong deletion

If we set **table[5] = EMPTY**:

~~~text
index:   4    5        6    7    8    9
        [15] [EMPTY] [37] [16] [27] [17]
~~~

Then search for **37** with h(37) = 4:

~~~text
slot 4: 15, mismatch
slot 5: EMPTY -> algorithm stops
=> wrongly reports ABSENT, even though 37 is still at slot 6
~~~

This bug breaks the invariant: search relies on the assumption that an inserted key **does not sit after the first EMPTY** on its own probe sequence.

### Using tombstones

Correct:

~~~text
index:   4    5          6    7    8    9
        [15] [DELETED]  [37] [16] [27] [17]
~~~

When searching for 37, hitting DELETED at slot 5 **continues** to slot 6 and finds it.

### Reusing tombstones: must avoid duplicate keys

If inserting **38**, h(38) = 5. Slot 5 is DELETED and reusable. Yet before placing 38 at slot 5, the algorithm must confirm **38 is not already sitting at a later slot after slot 5**.

~~~text
Insert 38:
    remember first tombstone at slot 5
    keep scanning 6, 7, 8, 9
    slot 10 is EMPTY -> confirm 38 absent
    place 38 at slot 5
~~~

A more dangerous case is **re-adding a key that already exists beyond a tombstone**. For example, inserting 37 again in the state above: rushing to place 37 at slot 5 would leave two records for key 37 at slots 5 and 6. A valid hash map must **update slot 6**, not insert a duplicate key.

**Alternative deletion policy:** **Backward-shift deletion** can shift suitable trailing elements backward after deletion to restore probe sequences. However, home slots and wrap-around cases must be accounted for; shifting every slot left unconditionally is wrong. Tombstones are easier to follow in an introductory lesson.

## 9. Rehashing: resolving long clusters and accumulated tombstones

**Rehashing** allocates a new slot table and reinserts **live keys** using the new table's hash function and capacity. Old tombstones are **not** carried over.

Two common cases:

1. **Grow capacity** when live keys are too large relative to capacity.
2. **Rebuild at the same capacity** when the table has many tombstones yet relatively few live keys.

~~~text
Old table:  [A] [DELETED] [B] [C] [DELETED] ...
                    |
                    v
          Scan all old slots
          Transfer only A, B, C
                    |
                    v
New table:  [B] [.] [A] [.] [C] ...   (example)

No old tombstones remain.
~~~

You should not simply copy old slots straight to the same indices if capacity or hashing rules changed: new positions must be recomputed so lookups find keys.

### Tracking two kinds of "fullness"

Let:

~~~text
n = count of OCCUPIED slots
d = count of DELETED slots
m = capacity

α_live = n / m
β_used = (n + d) / m
~~~

**α_live** reflects live records. **β_used** reflects the fraction of **non-EMPTY** slots, highlighting the risk that unsuccessful lookups must walk through many tombstones.

Example:

~~~text
m = 100
n = 20
d = 65

α_live = 20%
β_used = 85%
~~~

Even with only 20 live records, 85 slots **cannot serve as EMPTY stopping points** for lookups. Checking only α_live makes the table appear "very sparse" while lookups stay slow. Rehashing at the same capacity clears tombstones and lowers β_used.

### Rehash complexity

A rehash must scan old slots and place live records into the new table, so cost can be **O(m + n)** in old table size and live key count, assuming hashing/insertion costs match the model.

If capacity grows geometrically with a fixed load threshold and a good hash, expansion costs can be **amortized** across many insertions. Even so, **the single operation triggering a rehash can still be slow**, and worst-case lookup/insert under severe collisions can still be O(n).

## 10. Python model: linear probing with tombstones and rehash

The class below illustrates a **key → value** map with three slot states:

- **_EMPTY:** Never used since the latest rehash.
- **_DELETED:** Deleted a key; must continue probing on lookup.
- **(key, value):** Live record.

To keep practice clear, the class lets you configure initial capacity **11** and uses **hash(key) % capacity**. Small integer keys in the example hash to themselves in standard Python, so the table visually matches mod 11 arithmetic.

~~~python
_EMPTY = object()
_DELETED = object()


class LinearProbingMap:
    def __init__(self, capacity=11):
        if capacity < 2:
            raise ValueError("capacity must be at least 2")
        self._slots = [_EMPTY] * capacity
        self._size = 0
        self._deleted = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._slots)

    def _locate(self, key):
        """Return (found, index); index is slot to update or insert."""
        m = self.capacity
        home = hash(key) % m
        first_deleted = None

        for step in range(m):
            index = (home + step) % m
            slot = self._slots[index]

            if slot is _EMPTY:
                if first_deleted is not None:
                    return False, first_deleted
                return False, index

            if slot is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            stored_key, stored_value = slot
            if stored_key == key:
                return True, index

        if first_deleted is not None:
            return False, first_deleted
        raise RuntimeError("all slots are occupied")

    def _rehash(self, new_capacity):
        old_slots = self._slots
        self._slots = [_EMPTY] * new_capacity
        self._size = 0
        self._deleted = 0

        for slot in old_slots:
            if slot is _EMPTY or slot is _DELETED:
                continue
            key, value = slot
            found, index = self._locate(key)
            assert not found
            self._slots[index] = (key, value)
            self._size += 1

    def __setitem__(self, key, value):
        found, index = self._locate(key)
        if found:
            # Keep stored key object; only replace value.
            old_key, old_value = self._slots[index]
            self._slots[index] = (old_key, value)
            return

        # Keep non-EMPTY slot ratio at/below roughly 70%.
        # If mostly tombstones, clean at same capacity;
        # if live keys are too numerous, double capacity.
        if (self._size + self._deleted + 1) * 10 > self.capacity * 7:
            if (self._size + 1) * 10 <= self.capacity * 7:
                self._rehash(self.capacity)
            else:
                self._rehash(self.capacity * 2)
            found, index = self._locate(key)
            assert not found

        if self._slots[index] is _DELETED:
            self._deleted -= 1
        self._slots[index] = (key, value)
        self._size += 1

    def __getitem__(self, key):
        found, index = self._locate(key)
        if not found:
            raise KeyError(key)
        return self._slots[index][1]

    def __contains__(self, key):
        found, index = self._locate(key)
        return found

    def __delitem__(self, key):
        found, index = self._locate(key)
        if not found:
            raise KeyError(key)
        self._slots[index] = _DELETED
        self._size -= 1
        self._deleted += 1

    def debug_slots(self):
        """For lesson observation only; not a standard map API."""
        result = []
        for slot in self._slots:
            if slot is _EMPTY:
                result.append(".")
            elif slot is _DELETED:
                result.append("<DELETED>")
            else:
                result.append(slot[0])
        return result
~~~

### Trace example matching the 11-slot table steps

~~~python
table = LinearProbingMap(11)

for key in (15, 26, 37, 16, 27, 17):
    table[key] = f"value-{key}"

assert table.debug_slots() == [
    ".", ".", ".", ".", 15, 26, 37, 16, 27, 17, "."
]
assert table[27] == "value-27"
assert 38 not in table
assert len(table) == 6

del table[26]               # Slot 5 becomes tombstone.
assert table.debug_slots()[5] == "<DELETED>"
assert table[37] == "value-37"  # Still reachable past slot 5.

table[37] = "updated"        # Does not create duplicate key beyond tombstone.
assert table[37] == "updated"
assert len(table) == 5

table[38] = "new"            # Reuses tombstone at slot 5.
assert table.debug_slots()[5] == 38
assert table[38] == "new"
assert len(table) == 6
~~~

### Why does this class check key existence before rehashing?

If the caller only updates **an existing key**, size does not increase. The class searches first to update in place, avoiding **unnecessary table expansion** for a mere value replacement.

When a new insertion is needed, the class checks **projected β_used** against the 70% threshold. When the table holds many tombstones yet few live keys, it **rehashes at the same capacity**; when live keys are high, it **doubles capacity**.

### Limitations of the illustrative code

- This is an **educational model**, not meant to compete in performance with Python `dict`.
- Keys must be **hashable** and preserve stable hash/equality semantics while stored in the table. Mutating state used to compute a key's hash can break lookups.
- Does not support iteration in a guaranteed order, thread safety, or optimizing table shrinking after heavy deletions.
- **__delitem__** does not rehash immediately; consecutive deletions can leave many tombstones until the next insertion triggers cleanup. That is an illustrative trade-off, not optimal for every workload.
- **debug_slots** is for inspection only. Application code must not depend on internal slot ordering or hash-table layout.

### Why use two distinct sentinel objects?

In Python, **None** can be a valid key or value. Using None to represent EMPTY makes it hard to tell a valid None key apart from an empty slot. Using **`object()`** as distinct markers for EMPTY and DELETED ensures those two states **never collide with stored `(key, value)` tuples**.

## 11. Representation invariants of linear probing

A valid table must preserve these invariants:

1. **m > 0**, and slots hold only valid EMPTY, DELETED, or OCCUPIED states.
2. **0 ≤ n ≤ m**, where n equals OCCUPIED slot count; **d** equals DELETED slot count; **n + d ≤ m**.
3. No **two OCCUPIED slots hold keys considered equal**.
4. For every live key k at index j, walking its probe sequence from h(k) to j **encounters no EMPTY before j**. DELETED along the path is allowed.
5. Lookup uses the **same hash function**, same equality relation, and same probing rule as insert.
6. Rehash reinserts **every live key once**, drops tombstones, and preserves all logical key–value pairs.
7. Every probing loop must have a **bound of at most m steps** or an equivalent guarantee, preventing infinite loops.

### Brief proof of search correctness

Suppose k currently exists in the table at slot j. When k was inserted, the algorithm walked from h(k) to j without skipping any EMPTY slot along the way. Subsequent operations:

- **Updating a value:** does not move key positions.
- **Inserting another key:** fills free slots; never turns an OCCUPIED slot before j into EMPTY.
- **Deleting via tombstone:** only changes OCCUPIED to DELETED, creating no new EMPTY on the sequence.
- **Rehashing:** rebuilds the table and re-establishes invariants from scratch.

Hence, as long as k is live, searching from h(k) hits no EMPTY before k's position; it must reach slot j and match the key. Conversely, upon hitting EMPTY, k cannot lie farther along the same valid probe sequence. This explains why **EMPTY stops and DELETED continues**.

**Precondition:** Keys must have consistent hash and equality, without silently mutating in ways that alter logical hash positions while stored.

## 12. Complexity: average, worst case, and rehash

| Operation | With good hash, controlled load | Worst case |
| --- | --- | --- |
| Lookup key | Typically near **O(1) expected** | **O(n)** or O(m) probed slots |
| Insert new key | Typically near **O(1) expected**, excluding major rehash | **O(m)** probes, plus rehash cost |
| Update key | Typically near **O(1) expected** | **O(m)** |
| Delete via tombstone | Find slot then mark, typically near **O(1) expected** | **O(m)** to search |
| Full table rehash | Does not happen on every command | **O(m + n)** in old table size and live keys |
| Scan all slots | **O(m)** | **O(m)** |
| Table memory | **O(m)** | Also O(m), with m chosen relative to n |

If load factor is kept below a constant less than 1 and the system uses a well-dispersed hash, expected average probe count is small. Yet **expected Big-O is not a guarantee for every key**; keys with poor hashes or collision-inducing data can produce long clusters.

### Memory cost

Open addressing uses one slot array with state metadata, often giving better **cache locality** than scattered linked lists. In return, it requires **empty slots** for speed, and tombstones occupy probe space even after live records are gone.

During a rehash, old and new buffers may coexist temporarily, making **peak memory usage** higher than steady state.

## 13. Linear probing vs. chaining and other probing schemes

### 13.1. Separate chaining

In **separate chaining**, each bucket can hold multiple keys, e.g., via a linked list or bucket collection:

~~~text
bucket 4 -> (15) -> (26) -> (37)
~~~

Chaining does not look for the next empty slot in an open-addressed array as linear probing does. If a bucket receives too many keys, that chain still grows long; efficiency depends on hashing and bucket structure.

**Trade-off:** Easier element deletion from a bucket, yet typically carries link/allocation overhead and poorer memory locality than keeping elements contiguous in open addressing.

### 13.2. Quadratic probing

Instead of stepping one slot away from the home slot each time, offsets can grow quadratically, for example:

~~~text
p(k, i) = (h(k) + i*i) mod m
~~~

Widening jumps can reduce merging of contiguous runs caused by primary clustering. However:

- Keys with the **same h(k)** still follow the **same sequence**; secondary clustering can still occur.
- **Not every choice of m, step function, and load ratio guarantees visiting all m slots.** Parameters and load conditions must be chosen properly, or fallback handling designed when no slot is found.

### 13.3. Double hashing

Another option derives step size from a **second hash function**:

~~~text
p(k, i) = (h1(k) + i * h2(k)) mod m
~~~

When **h2(k)** depends on the key and meets compatibility with m, keys sharing a home slot can still follow distinct probe sequences, reducing sequence alignment compared to some alternatives.

To visit all m positions in a cycle, a key condition is **gcd(h2(k), m) = 1**, with non-zero step mod m. For instance, when m is prime, choosing step sizes in **1..m−1** makes them coprime with m.

### Comparison table

| Method | Idea | Advantage | Limitation |
| --- | --- | --- | --- |
| **Linear probing** | Probe +1 per step | Simple, contiguous access cache-friendly | **Primary clustering** |
| **Quadratic probing** | Probe by quadratic offset | Reduces tendency to form contiguous runs | Secondary clustering, requires careful parameter choice |
| **Double hashing** | Step by second hash | Reduces probe-sequence overlap | Extra hash computation, locality may be worse |
| **Separate chaining** | Multiple entries per bucket | Easier deletion, less dependent on EMPTY slots | Bucket/node overhead, collision chains can lengthen |

**There is no universally optimal method.** Weigh load ratio, deletion rate, key comparison cost, memory layout, and latency requirements.

## 14. Common mistakes

1. **"Same hash means same key."** False. Collisions can happen; key comparison is needed.
2. **"Linear probing only checks one extra slot."** False. It tries a contiguous run of slots, potentially spanning most or all of the table.
3. **"Stop at the end of the array."** False. Use modulo to wrap to slot 0, with a loop bound.
4. **"Deleting a key sets the slot to EMPTY."** False if other keys were pushed past that slot; tombstones or proven shifting are needed.
5. **"Hitting a tombstone means you can insert immediately."** Not necessarily. Must verify whether the key already exists further down.
6. **"Tracking only n/m suffices under heavy deletion."** No. **(n + d)/m** reveals how tombstones lengthen probes.
7. **"If the table isn't full, operations are always O(1)."** No. Long clusters cause many checks; worst case is O(m).
8. **"Growing capacity only requires extending the list and keeping old slots."** False if h(k) depends on m; live keys must be rehashed.
9. **"Rehashing must copy tombstones too."** False. Tombstones are not live keys.
10. **"Primary clustering only happens to keys with the same home slot."** False. Many home slots inside an occupied run contribute to extending it.
11. **"Expected probe formulas are absolute guarantees."** False. Estimates depend on hash distribution and table state assumptions.
12. **"Every hash table uses linear probing."** False. Libraries may use chaining, quadratic/probing variants, or other techniques.
13. **"A key can change its hash while in the table with no impact."** False. That can prevent lookups from reaching the key's location.
14. **"Linear probing is always worse than chaining."** Cannot be generalized: linear probing has strong locality and simplicity; chaining has different trade-offs.

## 15. Debugging checklist when a lookup unexpectedly misses

When a key is reported "absent" even though earlier code inserted it:

**Step 1 — Check h(k).** Do the hash function and current capacity give the expected home slot? Did the key mutate state used in hash/equality?

**Step 2 — Print the probe sequence.** Starting at h(k), list up to m indices modulo capacity to avoid out-of-bounds and infinite loops.

**Step 3 — Distinguish slot states.** EMPTY must stop; DELETED must continue. Do not use the same sentinel for both.

**Step 4 — Check prior deletions.** Did any path turn a tombstone straight to EMPTY and break the chain?

**Step 5 — Check updates/duplicate inserts.** Did code reuse a tombstone before scanning for an existing key further down?

**Step 6 — Check rehashing.** After capacity changed, were keys relocated under the new table, and were n/d counters updated accurately?

**Step 7 — Check load limits.** Are excessive tombstones or long clusters making queries very slow? What are current α_live and β_used?

**Step 8 — Check the contract.** Maps hold one value per key; sets hold membership only. Slot traversal order **is not a guaranteed insertion order**.

## 16. Boundary tests for implementations

Cases to test:

| Case | Expected behavior |
| --- | --- |
| Empty table, unknown key lookup | Reports absent, does not loop forever |
| Two keys sharing home slot | Both insert and look up properly |
| Key with home slot at final index | Probing wraps to slot 0 via modulo |
| Delete slot in middle of cluster | Subsequent keys still look up successfully |
| Insert existing key beyond tombstone | Updates only, creates no duplicate record |
| Insert new key after tombstone | Can reuse tombstone slot |
| Many tombstones | Rehashes/cleans per policy without losing live keys |
| Exceed load threshold | Grows table before running out of slots, rehashes keys |
| Negative keys, `None` key, and `None` value | Handled per hash/equality contract; no sentinel collision |

### Additional test example for the Python class

~~~python
def verify_linear_probing():
    m = LinearProbingMap(7)

    # Keys with home slot 6, wrapping past 0 and 1.
    m[6] = "six"
    m[13] = "thirteen"
    m[20] = "twenty"

    assert m.debug_slots()[6] == 6
    assert m.debug_slots()[0] == 13
    assert m.debug_slots()[1] == 20

    assert m[13] == "thirteen"
    del m[13]
    assert m[20] == "twenty"  # Continues past tombstone at 0.
    assert 13 not in m

    m[20] = "changed"          # Must not create duplicate key.
    assert len(m) == 2
    assert m[20] == "changed"

    m[27] = "twenty-seven"     # Can reuse tombstone.
    assert len(m) == 3
    assert m[27] == "twenty-seven"

    # Insert many keys to force capacity-growing rehash.
    for i in range(100, 140):
        m[i] = i * 10
    assert m.capacity > 7
    assert m[6] == "six"
    assert m[20] == "changed"
    assert m[27] == "twenty-seven"
    assert all(m[i] == i * 10 for i in range(100, 140))

    m[None] = None
    assert None in m
    assert m[None] is None
    del m[None]
    assert None not in m


verify_linear_probing()
~~~

**Technical note:** This is a test example based on the methods in the lesson, not a claim of having executed against a production environment. For production implementations, add load tests, intentionally hash-colliding keys, invariant checks after random operation sequences, and allocation-failure tests.

## 17. Choosing structures for practical problems

### Simple ID lookup

A hash table can give **fast average lookups** when keys hash well and load is moderate. Linear probing benefits from contiguous memory access; manage capacity and tombstones if deletions are frequent.

### Data with heavy add/delete churn

If workloads delete frequently, tombstones build up quickly. A cleanup strategy or alternative deletion approach is needed. Chaining can be more convenient for some node-management styles, despite memory overhead.

### Requiring traversal order

Linear probing **does not automatically guarantee insertion order or sorted order**. If output must appear in a deterministic order, use a structure with the right ordering contract, or sort keys on export.

### Unpredictable or collision-prone data

If many keys share home slots, linear probing can form long clusters and slow down operations. Evaluate **hash quality**, load ratios, memory limits, and risk of adversarial inputs degrading performance. Do not rewrite sensitive hash maps using a simple **k mod m** hash just because it is convenient in exercises.

### Comparing with arrays, trees, and other structures

- **Dynamic array:** `O(1)` element access by index, yet does not look up arbitrary keys directly.
- **Hash table:** Usually `O(1)` expected key lookup, while iteration order is not a core guarantee of generic hash implementations.
- **Balanced search tree:** `O(log n)` lookup/insert/delete and traversal by comparator, suitable when key ordering is needed.
- **Heap:** Optimizes retrieving highest-priority elements, does not replace hash maps for arbitrary key lookups.

Pick structures based on the **set of operations needed**, alongside time, memory, and correctness requirements.

## 18. Self-check

**Question 1.** How does linear probing resolve collisions? Write the formula for the i-th probe position with capacity m.

**Question 2.** With m = 11, h(k) = k mod 11, after inserting 15, 26, 37, which slot does each key sit in?

**Question 3.** In the table with 15, 26, 37, 16, 27, 17 from Section 4, which slots and how many slots must searching for 27 inspect?

**Question 4.** Why can keys with different home slots still merge into the same contiguous cluster?

**Question 5.** Distinguish primary clustering and secondary clustering in one sentence each.

**Question 6.** If 26 is deleted by setting slot 5 to EMPTY, why can a subsequent search for 37 fail even though slot 6 still holds 37?

**Question 7.** In a table with a tombstone at slot 5 and key 37 at slot 6, why must we not immediately insert a new record for key 37 at slot 5?

**Question 8.** With m = 100, n = 20, d = 65, compute α_live and β_used. Why can rehashing help even when live key count is low?

**Question 9.** A table has capacity m = 7, home slot = 6. What are the first three probe positions?

**Question 10.** How does unsuccessful lookup cost at α = 0.9 differ from α = 0.5 in the approximation model? Is this an absolute guarantee?

**Question 11.** When growing capacity from m to 2m, can we keep every key's index unchanged without recomputing hashes? Why?

**Question 12.** Why must tombstones be dropped during rehash?

**Question 13.** How does linear probing differ from quadratic probing and double hashing in how position sequences are generated?

**Question 14.** Why can adding a key have O(1) expected time yet still have calls costing O(n)?

**Question 15.** A program requires iterating keys in ascending order. Does linear probing guarantee that automatically? Name an alternative.

**Question 16.** State a positional invariant for every live key that explains why lookup is allowed to stop at EMPTY.

<details>
<summary>Answer hints</summary>

1. If the home slot is busy, try subsequent slots; **p(k,i) = (h(k)+i) mod m** for i from 0 to m−1.
2. **15 at slot 4, 26 at slot 5, 37 at slot 6**.
3. Checks **5, 6, 7, 8**; **4 slots** total, found at slot 8.
4. Once a run of slots is busy, any key whose home slot falls in that run is pushed to the end, making the run even longer.
5. Primary clustering is the formation/merging of **contiguous occupied runs**; secondary clustering is keys with the **same home slot** sharing a probe sequence in strategies like quadratic probing.
6. Searching for 37 starts at slot 4; hitting EMPTY at slot 5 stops early before reaching slot 6.
7. 37 already exists at slot 6; inserting right at the tombstone would create **two records for the same key** instead of updating.
8. **α_live = 0.20**, **β_used = 0.85**; tombstones lengthen probe sequences despite few live keys.
9. **6, 0, 1**.
10. Under the model assumptions, miss probes jump from roughly **2.5** at α = 0.5 to roughly **50.5** at α = 0.9. This is an **expected estimate**, not a hard bound for every table.
11. **No**. Home slots depend on modulo new capacity; they must be recomputed to keep probe paths valid.
12. Tombstones are not live records; keeping them inflates β_used and slows lookups; rehash only reinserts live keys.
13. Linear: **+1** step; quadratic: quadratic offset; double hashing: step size depends on a second hash function.
14. An operation can traverse a long cluster or trigger a rehash moving many records; expected O(1) holds only under suitable assumptions.
15. **No**. You can iterate **sorted(keys)** when needed, or choose an ordered tree map/set using a comparator.
16. From h(k) to the slot holding k along the probe chain, **there is no EMPTY before k's position**; thus seeing EMPTY before finding k proves k is absent.

</details>

## Key takeaways

**Linear probing** resolves collisions in an open-addressed hash table by trying slots **(h(k) + i) mod m** sequentially. The mechanism is simple and has contiguous-access advantages, yet suffers from **primary clustering**: contiguous busy runs elongate and drive up probe counts, especially at high load factors.

To be correct and efficient, distinguish **EMPTY/OCCUPIED/DELETED**, **never stop lookups at tombstones**, avoid inserting duplicate keys when reusing deleted slots, bound probe steps, maintain reasonable load, and **rehash** to expand or clear tombstones. When choosing linear probing over chaining or other probing rules, weigh hash quality, load distribution, time complexity, memory, and workload traits.
