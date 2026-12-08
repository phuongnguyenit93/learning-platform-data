# Open Addressing and Slot Probing Rules

A **hash table** uses a hash function to turn a key into a checkable location within a buffer. However, two distinct keys can target the same slot — a **collision**. One resolution approach is **open addressing**: all key–value pairs are stored directly inside the table's slots; if the intended slot is already occupied, we **probe** other slots according to a deterministic rule.

This lesson belongs to the **Hash Tables** chapter of the data structures module. The focus is not only the hash formula, but also **search invariants**, **safe insertion/deletion**, choosing probe sequences, and trade-offs among time, memory, and cache utilization. This forms the foundation for comparing hash tables against arrays, linked lists, tree-based sets/maps, heaps, and other indexing structures.

After this lesson, you will be able to:

1. Describe the difference between **open addressing** and **separate chaining**.
2. Compute probe sequences using **linear probing**, **quadratic probing**, and **double hashing**.
3. Distinguish the three slot states **EMPTY**, **OCCUPIED**, **DELETED** and explain why deletion requires care.
4. Implement lookup, insert/update, deletion, and rehashing while preserving invariants.
5. Analyze average cost, worst case, load factor, and the impact of collisions on performance.

## 1. What is open addressing?

Suppose the table has `m` slots numbered `0` through `m-1`. The initial hash function `h(k)` picks a **home slot** for key `k`:

\[
h(k)\in\{0,1,\ldots,m-1\}.
\]

If `h(k)` is empty, we can place `(k,v)` there. If the slot is already occupied by another key, **do not overwrite** the existing pair: try other positions along a **probe sequence**.

~~~text
         key k
           │
           ▼
       hash(k) mod m
           │
           ▼
      home slot h(k)
           │
           ├── empty ──────────→ can insert here
           │
           └── occupied ───────→ try next slot per rule
                                  │
                                  └── continue until finding
                                      matching key or suitable slot
~~~

In **open addressing**, pairs are stored inside **the table's own slot array**. By contrast, **separate chaining** places a list or collection at each bucket and stores colliding pairs inside that collection.

| Criterion | Open addressing | Separate chaining |
| --- | --- | --- |
| Where key–value pairs reside | Inside the table's slots | In groups/nodes linked to a bucket |
| On collision | Probe other slots | Add/search inside bucket collection |
| Table utilization | Must retain ability to find suitable slots; load usually kept below threshold | Can hold more pairs than buckets |
| Deletion | Must preserve probe paths, typically using **tombstones** | Remove element from bucket per collection rules |
| Memory and locality | Can be compact with contiguous access, especially linear probing | May need metadata/pointers; nodes can scatter |

**Open addressing does not mean** the allocator keeps opening extra memory regions on each collision. It names the **strategy of finding a free location inside the table** by probing. When the table gets too full, the structure normally must **grow capacity and rehash** to create room.

## 2. Probe sequences and conditions for accurate lookup

Let `p(k,i)` be the **i-th probed position** for key `k`, with `i=0,1,2,\ldots`. Normally:

\[
p(k,0)=h(k).
\]

When searching for a key, the program must follow the **same probing rule** used during insertion. If inserted by one rule and searched by another, the key sits in the table yet may **never be found**.

### Example: seven-slot array, linear probing

Suppose `m=7` and `h(k)=k\bmod 7` for positive integer keys. Insert `10,17,24,31` in order. All four have `h(k)=3`:

~~~text
Insert 10: try 3                         → place 10 at slot 3
Insert 17: try 3 (busy), 4               → place 17 at slot 4
Insert 24: try 3 (busy), 4 (busy), 5     → place 24 at slot 5
Insert 31: try 3, 4, 5 (all busy), 6     → place 31 at slot 6

index:    0     1     2     3     4     5     6
         ┌─────┬─────┬─────┬─────┬─────┬─────┬─────┐
table:   │  .  │  .  │  .  │ 10  │ 17  │ 24  │ 31  │
         └─────┴─────┴─────┴─────┴─────┴─────┴─────┘
                           ▲
                           h(k)=3 for all four keys
~~~

Looking up `24` must try **3 → 4 → 5** in order; it cannot conclude "24 is absent" just because the home slot holds key 10. Having to inspect three slots means this lookup uses **three probes**; actual cost depends on probe-sequence length and key comparison cost.

### Key invariant

For a key `k` stored at position `p(k,j)`, there must not be a true **EMPTY** slot at position `p(k,i)` with `i<j` along the key's relevant probe sequence. Because the search algorithm stops when encountering **EMPTY**, setting an intermediate slot to EMPTY along the path to the key causes subsequent keys to become "lost" to lookups.

This rule is why **deletion** in open addressing cannot simply "clear the value and mark EMPTY" as if the slot had never been used.

## 3. Linear probing

With **linear probing**, each attempt advances by one slot and wraps around to the beginning of the table:

\[
\boxed{p(k,i)=(h(k)+i)\bmod m,\quad i=0,\ldots,m-1.}
\]

Example with `m=7, h(k)=5`:

~~~text
i:            0   1   2   3   4   5   6
p(k,i):       5   6   0   1   2   3   4
~~~

For `m>0`, these m values visit **every one of the m slots exactly once**. Thus, if an empty slot exists, linear probing can find it in at most m checks — assuming no faulty early stopping or design error.

### Advantages

- Simple formula, easy to implement and prove correct.
- Adjacent slots sit close in memory, leveraging **spatial locality** and CPU caching.
- No separate node allocation per collision.

### Disadvantage: primary clustering

A contiguous run of occupied slots is called a **cluster**. Under linear probing, a new key whose home slot falls anywhere inside a cluster usually probes to the end of the cluster and lengthens it. This phenomenon is **primary clustering**.

~~~text
Example cluster:

index:   0   1   2   3   4   5   6   7
        [ . ][ . ][ K ][ K ][ K ][ K ][ . ][ . ]
                   └──────── cluster ────────┘

Keys with home slot 2, 3, 4, or 5 may all have to continue
to slot 6 if the key is not found earlier.
~~~

When the **load factor** is high, clusters can grow long, increasing probes for both hits and misses. Ensuring the table keeps plenty of unused slots is therefore nearly as important as the hash function itself.

## 4. Quadratic probing

Quadratic probing replaces linear offsets with a quadratic polynomial in the probe count:

\[
\boxed{p(k,i)=(h(k)+c_1i+c_2i^2)\bmod m.}
\]

Here `c_1` and `c_2` are implementation-chosen constants; parameters and table size must be chosen carefully to avoid repeating prematurely.

Simple example taking `c_1=0,c_2=1`, `m=11`, `h(k)=4`:

| i | i² | (4+i²) mod 11 |
| ---: | ---: | ---: |
| 0 | 0 | 4 |
| 1 | 1 | 5 |
| 2 | 4 | 8 |
| 3 | 9 | 2 |
| 4 | 16 | 9 |
| 5 | 25 | 7 |
| 6 | 36 | 7 (**repeats**) |

The sequence already repeats at step i=6: **not all slots are probed** before positions repeat. Thus one cannot assume `m` probes visit m distinct slots as in linear probing.

### Benefits and limitations

- Step distances spread farther apart, typically **reducing primary clustering** compared to linear steps.
- Keys with the same home slot and same formula still follow the **same probe sequence**; this is **secondary clustering**.
- **Does not guarantee reaching every empty slot** for all configurations. Table size, probe constants, and load thresholds must be designed together.

In the special case where `m` is an odd prime and `p(k,i)=h(k)+i^2\bmod m`, the positions at `i=0,1,\ldots,(m-1)/2` are distinct. Thus, if **fewer than half the slots currently hold live elements** and tombstone handling does not block reuse, an insertion looking for an open slot in that probe prefix will succeed. This is a **conditional guarantee for a specific configuration**, not a guarantee that every quadratic probing variant reaches all open slots.

Some designs with `m` a power of 2 use step sequences based on **triangular numbers** `i(i+1)/2` to visit all slots under a valid rule. However, do not apply that result to `i²` or arbitrary `m` without proof.

## 5. Double hashing

**Double hashing** derives the step size from a second hash function:

\[
\boxed{p(k,i)=\bigl(h_1(k)+i\,h_2(k)\bigr)\bmod m.}
\]

Different keys can use **different step sizes**, reducing coupling across probe sequences. However, choosing `h_2` has an important arithmetic condition:

\[
\gcd(h_2(k),m)=1.
\]

That means the step size and table size must be **coprime**. Then `h_1(k),h_1(k)+h_2(k),\ldots` (mod m) visits **all m positions** before repeating.

### Seven-slot example

Pick `m=7` (prime) and:

\[
h_1(k)=k\bmod 7,\qquad h_2(k)=1+(k\bmod 6).
\]

For `k=10`: `h_1(10)=3` and `h_2(10)=5`, giving:

~~~text
i:       0  1  2  3  4  5  6
slot:    3  1  6  4  2  0  5

Explanation: (3 + i*5) % 7
~~~

Since `gcd(5,7)=1`, this sequence visits all seven slots. When `m` is prime, picking `h_2` in `1..m-1` ensures `h_2` is coprime with `m`. If `m` is a power of 2, the step must be **odd** so it does not get trapped in a subset of slots.

**Counterexample:** `m=8` and `h_2(k)=2` yields positions `0,2,4,6,0,\ldots` (if `h_1=0`). Even if odd slots are empty, this probing **never** reaches them. Never use a step size of 0 or one not coprime with `m`.

### Trade-offs

Double hashing usually reduces clustering better than linear steps, yet requires computing two hash/step functions and accesses more scattered slots, which can be less cache-friendly. Actual performance depends on key type, table, CPU, load factor, and hash quality; formulas alone cannot rank them absolutely.

## 6. Three slot states: EMPTY, OCCUPIED, DELETED

An open-addressing table supporting deletion normally must distinguish:

| State | Meaning | May search stop here? | May insertion reuse it? |
| --- | --- | --- | --- |
| **EMPTY** | Slot **has never been used** in search paths since the relevant rehash | **Yes**: key cannot appear later in its sequence by invariant | Yes |
| **OCCUPIED** | Slot holds a valid key–value pair | Only stops with success if key matches; otherwise continue | No, unless updating that exact key |
| **DELETED** (*tombstone*) | Slot once held an element, now removed, yet keeps probe trail intact | **No**, must keep searching | Yes, **after checking no duplicate key exists later** |

In a hash table, **EMPTY is not the same as a null value**. For instance, users might validly store key `None` or value `None`; the structure needs state metadata or dedicated sentinels to tell them apart. A value in a DELETED slot is no longer a logical element even if old bytes remain in memory.

### Why is deleting by marking EMPTY wrong?

Returning to `m=7`, linear probing, keys 10,17,24,31 sharing home slot 3:

~~~text
Before deletion:
index:   0   1   2    3    4    5    6
        [ . ][ . ][ . ][10 ][17 ][24 ][31 ]

Delete key 17, wrongly marking slot 4 EMPTY:
        [ . ][ . ][ . ][10 ][ . ][24 ][31 ]
                             ^
                     key 24 is still at slot 5!

Search 24: check slot 3 (10), then slot 4 (EMPTY)
=> wrongly concludes 24 is absent.
~~~

The safe and easily explained approach sets slot 4 to **DELETED**:

~~~text
After proper deletion:
index:   0   1   2    3      4      5    6
        [ . ][ . ][ . ][10 ][ DEL ][24 ][31 ]

Search 24: slot 3 (10) → slot 4 (DEL, continue) → slot 5 (24, found).
~~~

**Tombstones protect lookup paths.** They also signal to insertion that the slot can be reused, though not as a reason to end key lookup.

## 7. Lookup, insert/update, and delete: one consistent procedure

All three operations must use the **same probing rule**, same key comparison, and same slot-state conventions. The algorithms below apply to open addressing in general, with `probe(k,i)` as the chosen probe position.

### 7.1. Key lookup

~~~text
find(key):
    for i = 0 .. capacity-1:
        index = probe(key, i)
        if state[index] == EMPTY:
            return NOT_FOUND
        if state[index] == OCCUPIED and keys[index] == key:
            return values[index]
        // DELETED or OCCUPIED with different key: continue
    return NOT_FOUND
~~~

**The loop bound** ensures termination if the table has no EMPTY slots, e.g., after many deletions leaving only tombstones. With linear probing or double hashing with coprime step, at most `capacity` probes visit distinct slots. With quadratic probing that does not visit all slots, one must still detect cycles or have a rehash/fallback policy; trying `m` times does not guarantee hitting an empty slot outside the probe sequence.

### 7.2. Inserting new keys or updating existing keys

The algorithm must not **reuse a tombstone immediately** if the map contract requires each key to appear at most once. If the key already sits **beyond the tombstone**, writing the new value into the tombstone creates two copies of the key.

Remember the first tombstone position, yet **keep searching**:

~~~text
put(key, value):
    first_deleted = NONE

    for i = 0 .. capacity-1:
        index = probe(key, i)
        if state[index] == OCCUPIED:
            if keys[index] == key:
                values[index] = value   // update, do not increase size
                return UPDATED

        else if state[index] == DELETED:
            if first_deleted == NONE:
                first_deleted = index

        else: // EMPTY: key search stops here
            target = first_deleted if present, else index
            write (key, value) at target; set OCCUPIED
            size += 1
            return INSERTED

    // Checked entire valid sequence without seeing EMPTY.
    if first_deleted != NONE:
        write at first_deleted, set OCCUPIED, size += 1
        return INSERTED
    else:
        grow_and_rehash() // or report FULL if bounded table
        retry put
~~~

In real implementations, check the **load threshold** and potentially rehash **before** inserting to avoid scanning an overly full table. If `grow_and_rehash` fails, return an error and keep existing data intact. The pseudocode presents logical ordering; it omits exception-handling details for payload copying.

**Tombstone example:** After deleting `17` from the linear table `[10, DEL, 24, 31]` at slots 3,4,5,6, we insert `38`, also with home slot 3.

~~~text
Probe for 38:
slot 3: 10, mismatch
slot 4: DELETED → remember candidate 4, continue
slot 5: 24, mismatch
slot 6: 31, mismatch
slot 0: EMPTY → guaranteed 38 is not later in sequence

Pick saved slot 4 to insert 38.
~~~

If instead of `38` we **re-add key `24`**, we must reach slot 5 and **update the value at slot 5**, never placing a duplicate key 24 in slot 4.

### 7.3. Key deletion

~~~text
remove(key):
    find OCCUPIED slot holding key along proper probe sequence
    if not found: return NOT_FOUND

    clear/free payload per ownership policy
    keys[index], values[index] are no longer logical elements
    state[index] = DELETED
    size -= 1
    deleted_count += 1
    return REMOVED
~~~

Wrongly deleting by setting `EMPTY` can make keys later in the same probe path unreachable. Some **linear probing** algorithms delete by shifting subsequent elements backward (*backward-shift deletion*), yet it must be proved each key remains reachable along its probe sequence. Do not apply that simple shift blindly to quadratic probing or double hashing variants.

### Post-operation invariants

For an open-addressing map storing one value per key:

1. Each logical key appears **at most once** in an OCCUPIED slot.
2. `size` equals the count of OCCUPIED slots.
3. `deleted_count` equals the count of DELETED slots.
4. `size + deleted_count \le capacity`.
5. Every OCCUPIED key is reachable via its own probe sequence without hitting a true EMPTY slot first.
6. Looking up a deleted key returns NOT_FOUND, while other keys remain unaffected.

If a structure allows **pairs with duplicate keys**, it is a **multimap** and needs a different lookup/deletion specification. This lesson's examples are **unique-key maps/sets**.

## 8. Python implementation: linear probing with tombstones

The following example illustrates a map using **linear probing**. It keeps three parallel arrays: `_states`, `_keys`, `_values`. Three state codes distinguish empty, occupied, and deleted, so **`None` keys or values can still be stored**.

Illustrative policy:

- Minimum initial capacity of 8 slots.
- Pick slot via `hash(key) % capacity` then probe linearly.
- If adding would bring `(size + deleted_count + 1) / capacity` to threshold 0.7, **grow** or **rehash at the same capacity to clear tombstones**.
- Updating an existing key **does not increment size**.
- Deleting a key marks a tombstone and drops references to old key/value.

~~~python
class LinearProbingMap:
    EMPTY = 0
    OCCUPIED = 1
    DELETED = 2

    def __init__(self, capacity=8):
        self._capacity = max(8, capacity)
        self._states = [self.EMPTY] * self._capacity
        self._keys = [None] * self._capacity
        self._values = [None] * self._capacity
        self._size = 0
        self._deleted = 0

    def __len__(self):
        return self._size

    def _find_slot(self, key):
        """Return (index, found). When absent, index is insertion candidate."""
        first_deleted = None
        start = hash(key) % self._capacity

        for step in range(self._capacity):
            index = (start + step) % self._capacity
            state = self._states[index]

            if state == self.OCCUPIED:
                if self._keys[index] == key:
                    return index, True
            elif state == self.DELETED:
                if first_deleted is None:
                    first_deleted = index
            else:  # EMPTY: stop searching and prefer tombstone if seen.
                return (
                    first_deleted if first_deleted is not None else index,
                    False,
                )

        # No EMPTY found. If tombstone exists, space remains to insert.
        return first_deleted, False

    def _rehash(self, new_capacity):
        """Build new table before publishing; drop all tombstones."""
        new_capacity = max(8, new_capacity)
        states = [self.EMPTY] * new_capacity
        keys = [None] * new_capacity
        values = [None] * new_capacity

        # Reinsert only live pairs using new capacity.
        for old_index, state in enumerate(self._states):
            if state != self.OCCUPIED:
                continue

            key = self._keys[old_index]
            value = self._values[old_index]
            start = hash(key) % new_capacity
            for step in range(new_capacity):
                index = (start + step) % new_capacity
                if states[index] == self.EMPTY:
                    states[index] = self.OCCUPIED
                    keys[index] = key
                    values[index] = value
                    break
            else:
                raise RuntimeError("New capacity lacks space")

        # Commit only after new table is fully prepared.
        self._states = states
        self._keys = keys
        self._values = values
        self._capacity = new_capacity
        self._deleted = 0
        # _size unchanged: logical key count remains as before.

    def put(self, key, value):
        index, found = self._find_slot(key)
        if found:
            self._values[index] = value
            return False  # Update existing key.

        # Effective load includes tombstones since they lengthen probes.
        if ((self._size + self._deleted + 1) * 10
                >= self._capacity * 7) or index is None:
            if (self._size + 1) * 10 >= self._capacity * 7:
                self._rehash(self._capacity * 2)  # Adding live key needs space.
            else:
                self._rehash(self._capacity)      # Clear tombstones.
            index, _ = self._find_slot(key)

        if self._states[index] == self.DELETED:
            self._deleted -= 1
        self._keys[index] = key
        self._values[index] = value
        self._states[index] = self.OCCUPIED
        self._size += 1
        return True  # Added new key.

    def get(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        return self._values[index]

    def contains(self, key):
        _, found = self._find_slot(key)
        return found

    def remove(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)

        value = self._values[index]
        self._states[index] = self.DELETED
        self._keys[index] = None
        self._values[index] = None
        self._size -= 1
        self._deleted += 1
        return value

    def debug_slots(self):
        """For illustration only: '.' empty, '*' tombstone."""
        result = []
        for index, state in enumerate(self._states):
            if state == self.EMPTY:
                result.append(".")
            elif state == self.DELETED:
                result.append("*")
            else:
                result.append(self._keys[index])
        return result


m = LinearProbingMap(capacity=8)
for key in (10, 18, 26):
    m.put(key, f"v{key}")

print(m.debug_slots())
# ['.', '.', 10, 18, 26, '.', '.', '.']

print(m.remove(18))        # v18
print(m.debug_slots())
# ['.', '.', 10, '*', 26, '.', '.', '.']

print(m.get(26))           # v26: passes through tombstone.
m.put(34, "v34")            # 34 % 8 == 2; reuses slot 3.
print(m.debug_slots())
# ['.', '.', 10, 34, 26, '.', '.', '.']

m.put(26, "updated")       # Update, does not add a second key 26.
print(len(m), m.get(26))   # 3 updated
print(m.contains(18))     # False
~~~

### How the example protects invariants

- `_find_slot` **continues past DELETED** and stops unsuccessfully only at EMPTY or upon exhausting probe limit.
- Upon seeing a tombstone, it saves `first_deleted` yet keeps scanning to see whether the key already exists later.
- `put` increments `_size` only when actually adding a new key; updating an old key preserves element count.
- `remove` decrements `_size` and increments `_deleted`, while dropping Python references to old key/value.
- `_rehash` builds **new arrays**, reinserts OCCUPIED pairs under the new size, and then replaces table state; no tombstones are carried into the new table.

**Scope of example:** `hash(key)` and key comparison must be **stable and consistent**; keys must be hashable. In Python, equal keys need equal hash values; do not use mutable objects whose hash/equality mutates after insertion. This code is for learning the structure; it does not support concurrency, arbitrary exceptions from custom hash/equality methods, or hard resource limits. Python's actual `dict` implementation is also far more complex and must not be assumed identical to this example.

## 9. Load factor, tombstones, and rehashing

Let:

- `m`: slot count (*capacity*) of the table.
- `n`: **OCCUPIED** slot count, also the map's logical key count.
- `d`: **DELETED** (*tombstone*) slot count.

Standard **load factor** is:

\[
\boxed{\alpha=\frac{n}{m}.}
\]

In tables using tombstones, one often also tracks **effective occupancy**:

\[
\boxed{\alpha_{\mathrm{eff}}=\frac{n+d}{m}.}
\]

Because tombstones **do not stop probe chains**, they can cause lookups to take many more attempts even when `n` is small.

### Example: few keys yet many tombstones

~~~text
capacity=8
OCCUPIED: 2 slots
DELETED:  5 slots
EMPTY:    1 slot

alpha     = 2/8 = 0.25
alpha_eff = 7/8 = 0.875
~~~

Looking only at `alpha=0.25` can mislead you into thinking the table is very sparse. Yet looking up an absent key can still pass many tombstones before hitting EMPTY. Implementation policy should therefore track deleted slots too, not only live keys.

### When to grow vs. when only to clear tombstones?

**Grow capacity** when live keys approach the designed load threshold; e.g., a table may choose 0.7 and double capacity.

**Clear tombstones** when few live keys exist yet `d` is large: build a new table of the **same capacity**, reinsert only the n live keys, and discard all deletion markers. After clearing, `n` is unchanged and `d=0`.

| Situation | Sensible action | Why |
| --- | --- | --- |
| `n/m` high | **Grow** and rehash | Needs more true empty slots so probe chains shorten. |
| `n/m` low yet `(n+d)/m` high | **Rehash at same capacity** | Clears tombstones without doubling capacity if n is small. |
| Nearly static data | Can pre-size capacity appropriately | Avoids multiple expansions when scale is known. |
| Many deletions and very few insertions | Can clean/shrink per policy | Avoids holding too many slots without thrashing continuously. |

The 0.7 threshold is **an illustrative choice**, not a law for every probing strategy. Quadratic probing may require a lower load limit depending on formula and table size. For double hashing, the step-size condition must also remain preserved after capacity changes.

### Rehashing is not copying slots verbatim

When `m` changes, `h(k) mod m` and the entire probe sequence change. **Never copy old slots verbatim into a larger array assuming positions remain valid.** You must:

1. Pick new capacity and initialize every slot to EMPTY.
2. Scan **OCCUPIED** slots in the old table, skipping EMPTY and DELETED.
3. For each pair, compute **hash/probe sequence for the new capacity** and reinsert.
4. Publish the new table only after preparing successfully and preserving all pairs.
5. Update `capacity`, keep `size=n`, reset `deleted_count=0`.

~~~text
Before:
capacity=7, pairs may sit at indices 3,5,6 due to collisions.

After growing to capacity=14:
No guarantee those keys still have home slots 3,5,6.
Must recompute home slots and probes in the 14-slot table.
~~~

### Rehash cost

Rehashing must inspect the old table and reinsert n pairs: **O(m+n)** basic operations in the simple model if all m slots are scanned and each pair inserts in O(1) average. With geometric growth and suitable load control, growths are sparse enough that insertion cost can achieve **O(1) expected amortized** time. **A single growth** can still require **O(m+n)** work, and worst-case collisions can be higher if hash assumptions fail.

If a table has many EMPTY slots, some implementations iterate data via an auxiliary structure, yet you must not assume rehashing depends only on key count without scanning or initializing the table buffer.

## 10. Complexity: depends on probe-sequence length

For a table with `m` slots and `n` live keys, lookup, insert, and delete costs are governed mainly by the **number of slots probed**, alongside hash computation and key comparison costs.

| Operation | Typical case with good hash, controlled load | Worst case | Explanation |
| --- | --- | --- | --- |
| Lookup existing key | **O(1) expected/average** | **O(m)** probes on full m-slot scan | May traverse colliding keys or tombstones. |
| Lookup absent key | **O(1) expected/average** | **O(m)** probes | Probes until EMPTY or probe limit. |
| Insert new key without grow | **O(1) expected/average** | **O(m)** probes | Needs free/tombstone slot and duplicate check. |
| Update existing key | **O(1) expected/average** | **O(m)** probes | Finds matching key before replacing value. |
| Delete by key | **O(1) expected/average** | **O(m)** probes | Locates key, marks tombstone. |
| Rehash to new table | **O(m+n)** assuming O(1) expected reinsert | Can be higher under bad collisions | Scans old table, reinserts n pairs. |
| Iterate all pairs by scanning slots | **O(m)** | **O(m)** | Must inspect each slot's state if no auxiliary index exists. |

**Explaining "expected/average":** O(1) claims usually assume a well-dispersed hash function, load kept below a suitable threshold, and constant-cost hashing/key comparisons. They are **not** guarantees of O(1) for every sequence of operations and every key. If a user can craft batches of keys sharing a probe sequence, cost can climb toward table size.

### Impact of load factor

When `\alpha=n/m` is small, abundant EMPTY slots help find free spaces and confirm absence early. As `\alpha` approaches 1, probes grow longer; with linear probing, contiguous OCCUPIED clusters can push time up rapidly. Tombstones worsen this because a deleted slot is still **not a stopping point**.

Hence a real implementation must choose:

- A **good hash function** for realistic key sets.
- A **probing rule suited** to `m` and memory layout.
- **Growth/cleanup thresholds** based on `n` and usually `d`.
- **Probe limits**, failure handling when insertion cannot proceed, and out-of-memory handling.

There is no universally optimal load threshold for every program: keeping a table sparse cuts probes yet uses more memory; raising the threshold saves empty slots yet can hurt speed.

### Time is more than Big-O

Linear probing inspects adjacent slots on the same cache line, sometimes outperforming strategies with fewer probes that jump across scattered addresses. Conversely, under severe clustering, linear probing reads many contiguous slots and still slows down. Actual timing must weigh **key comparison counts**, caching, metadata size, and CPU branch prediction.

For long string keys, hashing or equality comparison can take time proportional to **key length**. Then O(1) in table pair count **does not mean** O(1) in total input byte size.

## 11. Selecting a probing rule and testing

### Comparing the three rules

| Criterion | Linear | Quadratic | Double hashing |
| --- | --- | --- | --- |
| Typical formula | `(h(k)+i)%m` | `(h(k)+c1*i+c2*i²)%m` | `(h1(k)+i*h2(k))%m` |
| Covers all slots? | Yes, for `m>0` and up to m steps | **Not guaranteed automatically**; depends on m and coefficients | Yes if `gcd(h2(k),m)=1` |
| Clustering issue | Suffers primary clustering | Reduces primary, still has secondary clustering | Typically reduces probe-sequence sharing across keys |
| Memory locality | Usually favorable | More scattered access | Often most scattered |
| Implementation complexity | Low | Moderate, needs careful parameter choice | Moderate, needs proper step function |
| Ease of explanation and testing | Very high | Must verify visited position set | Must verify coprimality |

**Practical choice:** for an introductory lesson or small table needing easily proved code, linear probing is a solid starting point. Quadratic probing helps if the implementation uses verified parameters. Double hashing is an option when reducing clustering matters and paying a second step calculation is acceptable. Modern variants such as **Robin Hood hashing** also shift elements to bound probe length, yet carry distinct lookup/deletion invariants and cannot be arbitrarily mixed with this lesson's basic tombstone pseudocode.

### Test beyond "zero-collision" cases

Scenarios to verify independently:

| Test case | Setup condition | Required result |
| --- | --- | --- |
| Empty table | Nothing inserted | Any lookup returns absent; delete leaves table intact. |
| Repeated collisions | Many keys share home slot | No key overwritten; all remain retrievable. |
| Wrap around array end | Home slot near end and trailing slots occupied | Probing continues properly at slot 0. |
| Key update | `put` same key with new value | Value updated only, `size` does not increase. |
| Tombstone mid-search | Delete key inside a cluster | Later keys remain findable. |
| Tombstone reuse | Insert new key after deletion | No duplicate keys created, state counters accurate. |
| Table with no EMPTY | All slots OCCUPIED or DELETED | Lookup has probe limit; no infinite loop. |
| Rehash with tombstones | Grow or clean table | Only live pairs reinserted, `deleted_count=0`. |
| `None` key or value | Use independent state metadata | Do not confuse `None` with EMPTY/DELETED. |
| Allocation failure | Grow cannot allocate new buffer | Old data and invariants stay intact. |
| Early quadratic repeat | Parameters visit only part of slots | Implementation does not hang and has handling policy. |
| Double hash bad step | `gcd(step,m)>1` | Detect risk of missing other free slots. |

### Checking invariants after an operation sequence

For a unique-key map, an independent reference map can verify logic: after every insert/update/delete, for all test keys, lookup results must match. Simultaneously assert:

\[
\begin{aligned}
\text{size} &= \#\{\text{OCCUPIED}\},\\
\text{deleted} &= \#\{\text{DELETED}\},\\
0 &\le \text{size}+\text{deleted}\le m.
\end{aligned}
\]

For each OCCUPIED key, replay its probe sequence and verify **no EMPTY slot appears before the key itself**. This check catches tombstone bugs, resizing capacity without rehashing, and metadata accounting errors.

### When not to choose open addressing?

Open addressing is not the best choice for every system:

- If **stable element pointers/addresses** are needed, rehashing and moving slots can invalidate old references. Node-based structures can sometimes be handier.
- If **sorted key iteration** or range queries are required, a balanced search tree can suit better than a hash table.
- If searching an element in a **very small array**, linear scan can be simpler and sometimes faster due to minimal metadata; measure on real data.
- If load is chronically very high or insert/delete churn is heavy, tombstone and rehash policies need careful engineering; **separate chaining** can be more convenient for some workloads.
- If **worst-case** time guarantees under adversary-controlled inputs are mandatory, average O(1) of a hash table is not enough. Apply resource bounds, suitable hash/structure choices, or use trees with O(log n) bounds when required.

## 12. Self-check exercises

### Exercise 1 — Linear probing

A table has `m=7` and `h(k)=k\bmod 7`, initially empty. Insert `14,21,28` linearly in order. Which slot does each key occupy?

**Answer:** All three have home slot 0. Key 14 enters slot 0, 21 checks 0 then enters 1, 28 checks 0 and 1 then enters 2.

### Exercise 2 — Why tombstones?

After inserting `10,17,24` at slots 3,4,5 of an `m=7` table via linear probing, we delete 17. If slot 4 is changed straight to EMPTY, will finding 24 work?

**Answer:** No. Searching for 24 checks slot 3 holding 10, hits EMPTY at slot 4, and stops unsuccessfully before reaching slot 5. Must use DELETED or a proven-correct relocation algorithm.

### Exercise 3 — Tombstones and duplicate keys

A table has key 10 at slot 3, slot 4 is DELETED, and key 24 at slot 5. What must `put(24,new_value)` do?

**Answer:** Continue past slot 4, find key 24 at slot 5, and **update the value**. Must not place a second copy of key 24 in the tombstone at slot 4.

### Exercise 4 — Double hashing and step size

With `m=8`, `h_1(k)=0`, and `h_2(k)=2`, list the first six probe positions. Why can insertion fail even with empty slots remaining?

**Answer:** `0,2,4,6,0,2`. The sequence visits only even slots because `gcd(2,8)=2`; odd slots are never probed.

### Exercise 5 — Quadratic probing

With `m=11`, `h(k)=4`, and `p(k,i)=(4+i^2)\bmod 11`, list positions from `i=0` to `i=6`. Are there 11 distinct positions?

**Answer:** `4,5,8,2,9,7,7`. No: position 7 repeats at i=6; this formula does not automatically guarantee visiting all slots.

### Exercise 6 — Effective load factor

A table has `m=16` slots, `n=5` OCCUPIED slots, and `d=3` tombstones. Compute `alpha` and `alpha_eff`.

**Answer:** `alpha=5/16=0.3125`; `alpha_eff=(5+3)/16=0.5`. Logical element count is 5, yet 8 slots are no longer EMPTY.

### Exercise 7 — Rehashing

Integer keys `10,17,24` sit in an `m=7` table under `h(k)=k mod m`. If `m` changes to 11, can we copy old slots verbatim and keep lookup working?

**Answer:** No. Must recompute home slots and probe under 11 slots. Now home slots are `10,6,2` respectively and no longer collide. Keeping old positions can prevent lookups under the new hash function from finding keys.

### Exercise 8 — Is O(1) guaranteed in every case?

A table has load factor under 0.7 yet many keys share the same home slot. Can we assert every lookup reads only one slot?

**Answer:** No. Collisions can still create long probe sequences; O(1) is generally an average/expected estimate assuming suitable hash distribution, while the worst case may probe O(m) slots.

### Exercise 9 — Recognizing structural requirements

An application stores records by ID, mostly performs exact ID lookups, needs no key ordering, and can reallocate tables. Conversely, another application must query all IDs from 1000 to 2000 in ascending order. Which structure fits each case?

**Answer hint:** An open-addressing hash table is a solid candidate for exact lookups with controlled load. An ordered balanced search tree or sorted index suits range queries and ordered traversal better.

### Exercise 10 — Physical vs. logical deletion

A deleted element is marked DELETED. Is it still counted in `size`? When rehashing only OCCUPIED elements into a new table, how does the tombstone count change?

**Answer:** Tombstones **are not counted in size** because they are not live logical keys. After rehashing only live pairs, `size` remains the same and tombstone count resets to 0.

---

**Key takeaway:** **Open addressing** resolves collisions by **probing slots inside the hash table itself**. Linear probing is simple and cache-friendly yet prone to clustering; quadratic probing needs parameter selection to avoid repeating early; double hashing needs a **step size coprime with capacity** to visit enough slots. On deletion, **tombstones are not EMPTY**: lookups must probe past them, while insertions must avoid placing duplicate keys ahead of existing keys. Performance depends on the **hash function, probe sequence, load factor, tombstones, and rehashing policy**, not just the data structure's name.
