# Tombstones and Why a Deleted Slot Cannot Simply Be Marked Empty

In a **hash table** using **open addressing**, two distinct keys can collide and share a **probe sequence**. When deleting a key in the middle of a sequence, can we simply set that slot to **EMPTY**?

The answer is **no, if the search algorithm treats EMPTY as "the key does not exist"**. Setting the slot to EMPTY can sever the probe path to another key still in the table. To distinguish a **slot never used on a probe sequence** from a **slot that once held a key that was deleted**, many implementations use a third state: **DELETED**, also called a **tombstone**.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will establish probe-sequence invariants, prove the bug from wrong deletion, design **lookup – insert – delete**, analyze time/memory costs, and cover rehashing policy. This connects to arrays, dynamic arrays, linked lists, stacks, queues, sets/maps, trees, heaps, and graphs: each structure has different state-maintenance rules, so one structure's deletion rule cannot be copied blindly onto another.

## 1. Context: collisions and open addressing

A hash table turns a key into an initial slot using a **hash function**. For a table with **m slots**, a simple model is:

\[
h(k)=\operatorname{hash}(k)\bmod m.
\]

When two keys share the same starting position, a **collision** occurs. One resolution strategy is **open addressing**: keep entries **right inside the table's slot array**, probing other positions sequentially until finding the key or a place where it can sit.

With **linear probing**:

\[
p_j(k)=\bigl(h(k)+j\bigr)\bmod m,\qquad j=0,1,\ldots,m-1.
\]

Example m = 7, h(k) = k mod 7. Three keys 10, 17, and 24 all have h = 3:

~~~text
Index:     0      1      2      3      4      5      6
         ┌──────┬──────┬──────┬──────┬──────┬──────┬──────┐
Slot:    │EMPTY │EMPTY │EMPTY │ 10   │ 17   │ 24   │EMPTY │
         └──────┴──────┴──────┴──────┴──────┴──────┴──────┘
                               ▲      ▲      ▲
Probe chain for 24:            3  →   4  →   5
~~~

To find **24**, the program checks slot 3, sees key 10; moves to 4, sees 17; reaches 5 to find 24. The **probing rule** is what placed key 24 at 5 despite initial hash slot 3.

**Note:** this is a linear probing example. Quadratic probing, double hashing, and other open-addressing strategies use different position sequences, yet all must preserve the ability to **find keys using the same rule used during insertion**.

## 2. Three states of a slot: EMPTY, OCCUPIED, DELETED

When deletion is supported, representing a slot with only "has key" or "no key" is not enough for probing strategies that stop early at empty slots.

| State | Meaning | Search hitting this state | Insert hitting this state |
| --- | --- | --- | --- |
| **EMPTY** | Empty slot **never holding an entry in probe history since initialization/latest relevant rehash** in the tombstone model | Can **conclude key is absent** and stop here | Can insert here if no duplicate key was seen earlier |
| **OCCUPIED** | Slot holding a valid **(key, value)** pair | Compare key; if different, probe onward | If same key, update; if different, probe onward |
| **DELETED** | Slot was previously used; old entry logically removed | **Must not stop**: must probe onward | Can remember as reusable spot, yet must check for duplicate keys further ahead |

In many implementations, **DELETED** is a **state marker**, no longer holding a valid element. It must be distinguished from a **key equal to None/null** or a **data value equal to None/null** if the API permits those values.

~~~text
EMPTY      = no entry has ever passed through this spot under storage rules
OCCUPIED   = currently holds a live entry
DELETED    = held an entry, that entry no longer exists,
             yet we must keep a trail so probing is not cut off
~~~

**Distinguishing "logically empty" from the algorithm's "EMPTY":** both EMPTY and DELETED **hold no live element**; however, only EMPTY may serve as a **search-termination marker** in this design.

## 3. Wrong deletion: one EMPTY slot breaks lookup for a live key

Returning to the table with 10, 17, 24 at indices 3, 4, 5:

~~~text
Before deletion:

index:       0      1      2      3      4      5      6
           [ E ][ E ][ E ][ 10 ][ 17 ][ 24 ][ E ]
                              └──────┬──────┘
                              collision chain
~~~

Suppose we **delete 17 by setting slot 4 to EMPTY**:

~~~text
After WRONG deletion:

index:       0      1      2      3      4      5      6
           [ E ][ E ][ E ][ 10 ][ E ][ 24 ][ E ]

find(24):
    check index 3 -> OCCUPIED(10), does not match 24
    check index 4 -> EMPTY
    STOP: "24 not present"    <-- WRONG: 24 is still at index 5.
~~~

The bug happens because the probing algorithm relies on the rule:

> **Upon seeing EMPTY, we may stop because no live key could have been inserted past that EMPTY slot under the same insertion and probing rules.**

Before deletion, placing 24 at 5 was valid because slot 4 was occupied by 17. Marking 4 as EMPTY invalidates the **condition permitting search to stop early**, even though 24 was never deleted.

Solution using a marker:

~~~text
After PROPER deletion with tombstone:

index:       0      1      2      3      4      5      6
           [ E ][ E ][ E ][ 10 ][ D ][ 24 ][ E ]
                                    ▲
                             DELETED, not EMPTY

find(24):
    3 -> OCCUPIED(10) => continue
    4 -> DELETED      => continue
    5 -> OCCUPIED(24) => FOUND
~~~

This is the core reason for **tombstones**: **preserving the ability to walk past a formerly occupied slot to find entries lying farther along the same probe sequence**.

## 4. Search invariant: no EMPTY before a live key

Let **P(k) = (p₀, p₁, …)** be the probe sequence the algorithm uses for key k. For a key k currently living at position pⱼ, the essential invariant is:

\[
\forall\, i<j:\quad state[p_i]\ne EMPTY.
\]

In other words: **there is no EMPTY slot before k's storage slot along k's own probe path**.

Positions before k may be **OCCUPIED by other keys** or **DELETED**, yet must not carry a state that causes search to conclude "nothing lies beyond here".

### Why is this condition enough so search never misses?

Suppose we search for k by:

1. Probing the exact sequence P(k).
2. Returning the result if OCCUPIED with a matching key is seen.
3. Continuing if OCCUPIED with a different key or DELETED is seen.
4. Concluding not found if EMPTY is seen.

If k truly lives at pⱼ, by the invariant every preceding position is non-EMPTY. Therefore the algorithm **cannot stop at EMPTY before reaching pⱼ**. Upon reaching pⱼ, it identifies key k accurately.

### How does tombstone deletion preserve the invariant?

Replacing an OCCUPIED slot with DELETED leaves that slot **still non-EMPTY**, so it introduces no new stopping point along any live key's probe path. That differs fundamentally from replacing it with EMPTY.

**Important assumption:** all inserts, lookups, and deletions must use the **same hash/probe rules**, and keys must not mutate in ways that alter hash/equality after being stored.

## 5. Lookup algorithm: stop on EMPTY, continue on DELETED

Pseudocode to look up key k with possible tombstones:

~~~text
find(k):
    for each position p in probe sequence P(k), up to m attempts:
        if slot[p] == EMPTY:
            return NOT_FOUND

        if slot[p] == DELETED:
            continue

        # OCCUPIED:
        if slot[p].key == k:
            return slot[p].value

    return NOT_FOUND
~~~

**Why bound the probe count?** A table might have no EMPTY slots left—for example, every slot is OCCUPIED or DELETED. Then there is no EMPTY to stop on; an unbounded "loop until EMPTY" search for an absent key could **hang forever**.

With linear probing and m slots, checking at most m positions inspects each slot once. With other probing strategies, check **probe-sequence length and coverage**; not every probe formula visits all m slots if parameters are unsuitable.

### Looking up an absent key

Suppose 17 is deleted, leaving the table:

~~~text
[ E ][ E ][ E ][ 10 ][ D ][ 24 ][ E ]
~~~

Look up key **31** (also hashing to 3):

~~~text
3: OCCUPIED(10) -> continue
4: DELETED      -> continue
5: OCCUPIED(24) -> continue
6: EMPTY        -> conclude 31 does not exist
~~~

DELETED preserves correctness, yet forces unsuccessful lookups to probe farther. If many tombstones accumulate, absent-key query cost can rise noticeably.

## 6. Proper deletion: replace OCCUPIED with DELETED

Procedure to delete key k:

1. **Locate k** along the right probe sequence.
2. If not found, report per API contract: raise an error or return False.
3. If found at position p, **clear the live `(key, value)` pair** and set **state[p] = DELETED**.
4. Decrement **live entry count (live size)** by one; increment tombstone count.
5. Consider rehashing if tombstones have accumulated beyond policy.

~~~text
delete(17):

index 3: OCCUPIED(10)
index 4: OCCUPIED(17) -> replace with DELETED
index 5: OCCUPIED(24) -> unchanged

live = live - 1
tombstones = tombstones + 1
~~~

**You do not need to keep the deleted value inside the tombstone.** A good implementation stores only the DELETED state, clearing references to the **old key and value** from the slot. That avoids holding onto removed objects longer than intended. The DELETED metadata itself is what the algorithm needs, not the old payload.

Note that **deleting an existing entry** pays the cost of **finding its position** first. Setting state to DELETED once the index is known is O(1), yet finding the index can probe many slots.

## 7. Inserting a new key: reuse tombstones while preventing duplicate keys

Tombstones create reusable space. However, **hitting DELETED does not mean you can insert immediately and stop** if the map requires **one entry per key**.

In the same table:

~~~text
index:       3      4      5      6
           [ 10 ][ D ][ 24 ][ E ]
~~~

If calling **put(24, "new")** and the algorithm inserts **right into slot 4 where it saw DELETED**, the table ends up with **two entries for key 24**:

~~~text
WRONG:     [ 10 ][ 24 new ][ 24 old ][ E ]
~~~

Subsequent `find(24)`, `delete(24)`, or size calculations behave inconsistently. Thus insertion must:

1. Remember the **first DELETED position** along the probe path.
2. **Continue probing** to confirm the key does not already exist further down.
3. If a duplicate key is found, **update in place** rather than creating a new entry.
4. If EMPTY is hit without seeing a duplicate key, insert at the **remembered first tombstone**, or at EMPTY if none was seen.
5. If the full valid sequence is probed without seeing EMPTY, still insert at the remembered tombstone; if no usable slot exists, the table is full under the current strategy.

Pseudocode:

~~~text
put(k, v):
    first_deleted = NONE

    for p in probe sequence P(k), limit m positions:
        if slot[p] == OCCUPIED:
            if slot[p].key == k:
                slot[p].value = v   # Update, do not increment key count.
                return UPDATED

        else if slot[p] == DELETED:
            if first_deleted == NONE:
                first_deleted = p

        else:  # EMPTY
            target = first_deleted if present, else p
            slot[target] = OCCUPIED(k, v)
            return INSERTED

    if first_deleted != NONE:
        slot[first_deleted] = OCCUPIED(k, v)
        return INSERTED

    return TABLE_FULL
~~~

**Why is insertion allowed to stop on EMPTY?** Under our invariant, if key k existed **after** an EMPTY slot along the same path, the search invariant would already be violated. Thus upon hitting EMPTY, we know no live key k lies further down, so we can safely reuse the previously seen DELETED slot.

## 8. Four insertion scenarios to distinguish

### 8.1. No tombstone, hits EMPTY

~~~text
Before: [10][17][ E ][ E ]   (same initial hash)
put(24):
After:  [10][17][24 ][ E ]
~~~

Inserts at the first EMPTY, incrementing **live** by 1; tombstone count unchanged.

### 8.2. Tombstone present, inserting an absent key

~~~text
Before: [10][ D ][24 ][ E ]
put(31):
After:  [10][31 ][24 ][ E ]
~~~

Must probe past 24 to verify 31 is absent. Then reuses D, so **live increases by 1, tombstones decreases by 1**.

### 8.3. Tombstone present, yet key exists further down

~~~text
Before: [10][ D ][24:old][ E ]
put(24, new):
After:  [10][ D ][24:new][ E ]
~~~

Live unchanged, tombstones unchanged. This is the exact case catching the **"insert straight into tombstone"** bug.

### 8.4. No EMPTY left

~~~text
Before: [D][20][D][13][D]

put(k) must probe finitely:
- If k is present, update.
- If absent, reuse a valid D.
- If all slots are OCCUPIED by other keys, report full or resize.
~~~

A table full of DELETED still has **physical room** for new entries, yet **probe cost** can be very high since no EMPTY marker remains for early termination.

## 9. Illustrative implementation: linear-probing hash map with tombstones

To make the rules clear, the Python example below uses a **fixed-capacity array** and two distinct marker objects. Each slot takes one of three forms:

- **_EMPTY**: unused.
- **_DELETED**: previously used, deleted.
- **(key, value)**: live entry.

**Do not use None as a marker**, because `None` can be a valid key or data value.

~~~python
_EMPTY = object()
_DELETED = object()


class TombstoneHashMap:
    """Open-addressing linear-probing hash map without auto-resize.

    Used to observe EMPTY and DELETED clearly.
    """

    def __init__(self, capacity=7):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._slots = [_EMPTY] * capacity
        self._live = 0
        self._deleted = 0

    def __len__(self):
        return self._live

    @property
    def capacity(self):
        return len(self._slots)

    @property
    def tombstones(self):
        return self._deleted

    def _probe_indices(self, key):
        m = self.capacity
        start = hash(key) % m
        for step in range(m):
            yield (start + step) % m

    def _find_index(self, key):
        for index in self._probe_indices(key):
            slot = self._slots[index]
            if slot is _EMPTY:
                return None
            if slot is _DELETED:
                continue
            stored_key, _ = slot
            if stored_key == key:
                return index
        return None

    def contains(self, key):
        return self._find_index(key) is not None

    def get(self, key, default=None):
        index = self._find_index(key)
        if index is None:
            return default
        return self._slots[index][1]

    def put(self, key, value):
        first_deleted = None

        for index in self._probe_indices(key):
            slot = self._slots[index]

            if slot is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            if slot is _EMPTY:
                target = (
                    first_deleted if first_deleted is not None
                    else index
                )
                self._slots[target] = (key, value)
                self._live += 1
                if first_deleted is not None:
                    self._deleted -= 1
                return

            stored_key, _ = slot
            if stored_key == key:
                # Key already exists: replace value only.
                self._slots[index] = (key, value)
                return

        # Probed all capacity slots without seeing EMPTY.
        if first_deleted is not None:
            self._slots[first_deleted] = (key, value)
            self._live += 1
            self._deleted -= 1
            return

        raise OverflowError("Table full: needs capacity growth or rehash")

    def delete(self, key):
        index = self._find_index(key)
        if index is None:
            raise KeyError(key)
        self._slots[index] = _DELETED
        self._live -= 1
        self._deleted += 1

    def debug_states(self):
        result = []
        for slot in self._slots:
            if slot is _EMPTY:
                result.append("EMPTY")
            elif slot is _DELETED:
                result.append("DELETED")
            else:
                result.append("OCCUPIED")
        return result


table = TombstoneHashMap(capacity=7)
table.put(10, "ten")
table.put(17, "seventeen")
table.put(24, "twenty-four")
assert table.get(24) == "twenty-four"
assert table.debug_states()[3:6] == [
    "OCCUPIED", "OCCUPIED", "OCCUPIED"
]

table.delete(17)
assert table.debug_states()[4] == "DELETED"
assert table.contains(24)     # Still passes through position 4.
assert not table.contains(17)
assert table.tombstones == 1

table.put(24, "updated")
assert len(table) == 2        # Does not create key 24 a second time.
assert table.tombstones == 1
assert table.get(24) == "updated"

table.put(31, "thirty-one")
assert table.debug_states()[4] == "OCCUPIED"
assert table.tombstones == 0
assert len(table) == 3
~~~

**Purpose of the example:** makes the three states and probing mechanism observable. This class **does not auto-grow capacity**, is not tuned for production workloads, and offers no thread safety under concurrent mutation. The next sections explain why real implementations add a **resize/rehash** policy.

### Testing when key or value is None

~~~python
another = TombstoneHashMap()
another.put(None, None)

assert another.contains(None)
assert another.get(None) is None
assert len(another) == 1

another.delete(None)
assert not another.contains(None)
assert len(another) == 0
~~~

You cannot use **get(key) is None** to infer a key does not exist, since **None** can be a valid data value. You need **contains**, a **dedicated sentinel**, or a result type distinguishing presence/absence.

## 10. Special scenario: all slots are DELETED

Suppose capacity = 3; insert keys 0, 1, 2 in order, then delete all three:

~~~text
Initially:           [E][E][E]      live=0, deleted=0
After insert 0,1,2:  [0][1][2]      live=3, deleted=0
After delete 0,1,2:  [D][D][D]      live=0, deleted=3
~~~

The table is **logically empty** because no keys remain, yet **contains no EMPTY slot**. Looking up an absent key must terminate after probing at most 3 slots; insertion must be able to **reuse DELETED even when no EMPTY is ever encountered**.

~~~python
small = TombstoneHashMap(capacity=3)
for key in [0, 1, 2]:
    small.put(key, str(key))

for key in [0, 1, 2]:
    small.delete(key)

assert len(small) == 0
assert small.tombstones == 3
assert small.debug_states() == ["DELETED", "DELETED", "DELETED"]

assert not small.contains(99)   # Terminates finitely.
small.put(3, "three")            # Reuses one tombstone.
assert small.get(3) == "three"
assert len(small) == 1
assert small.tombstones == 2
~~~

**Common mistake:** writing an insertion loop accepting only EMPTY slots, or a search loop terminating only upon hitting EMPTY. Both fail or hang when a table is completely full of DELETED slots.

## 11. Complexity: live, deleted, and ever-used slots

Let:

- **m**: total number of slots in the table.
- **n**: number of live **OCCUPIED** entries.
- **t**: number of **DELETED** slots.
- **e**: number of **EMPTY** slots.

State counting invariant:

\[
m=n+t+e,\qquad 0\le n+t\le m.
\]

We can define two ratios:

\[
\alpha_{\mathrm{live}}=\frac{n}{m},\qquad
\alpha_{\mathrm{used}}=\frac{n+t}{m}.
\]

**Live load factor** tells how many slots hold valid data. **Used/effective load factor** tells how many slots are **no longer EMPTY**, including tombstones. Under strategies that stop probing at EMPTY, the second ratio matters heavily for **unsuccessful lookup** cost.

Example:

~~~text
capacity = 10
OCCUPIED = 3
DELETED  = 6
EMPTY    = 1

alpha_live = 3/10 = 0.30
alpha_used = 9/10 = 0.90
~~~

Looking at **0.30** alone might suggest the table is wide open; in reality, searches for absent keys still have to walk past many tombstones before hitting EMPTY. **Accumulating tombstones slows a table down even when live keys are very few**.

Under well-distributed hashing, properly maintained load factor, and sensible reuse/rehash policies, lookup/insert/delete can achieve **O(1) expected time**. However, **worst case is O(m) for one search**, e.g., heavily colliding keys or a table packed with non-EMPTY slots.

| Operation | Actual work | Ideal target cost | Worst case |
| --- | --- | --- | --- |
| Lookup present/absent | Probe until key or EMPTY / sequence end | O(1) expected | O(m) |
| Insert/update | Probe, avoid duplicate key, pick EMPTY/DELETED | O(1) expected | O(m) |
| Delete by key | Search then mark DELETED | O(1) expected | O(m) |
| Mark slot once **index is known** | Change OCCUPIED to DELETED | O(1) | O(1) |
| Rehash whole table | Scan m slots and reinsert n live entries | O(m+n) expected, plus new-table allocation | Depends on hashing and collision handling |

Big-O in m omits hashing or comparison cost for complex keys. If keys are long strings of length L, a hash/comparison can involve work in L; analyze under the specific cost model.

## 12. Why rehash to clear tombstones?

**Rehashing** allocates a new table with slots initialized to EMPTY, then **reinserts only live OCCUPIED entries**. Tombstones are **not copied** to the new table:

~~~text
Old table:
    [D][10][D][24][E][D][31]   live=3, tombstones=3

Create new table:
    [E][E][E][E][E][E][E]       live=0, tombstones=0

Reinsert only the three live (key, value) pairs:
    [ ... 10 ... 24 ... 31 ... ]  tombstones=0
~~~

Because storage positions depend on **hash(key) mod capacity** and probe sequences, when **capacity changes**, old indices cannot simply be preserved; live entries must be **re-placed under the new table's rules**. Even when keeping the same capacity solely to strip tombstones, reinserting restores probe paths free of DELETED clutter.

An illustrative policy:

- **Grow capacity** when used-slot ratio \((n+t)/m\) exceeds a threshold, such as 0.70–0.80 depending on implementation.
- **Rehash at the same capacity** if n remains low yet t is high, purging tombstones without inflating long-term memory.
- **Shrink** when n stays low and memory policy permits, avoiding continuous expand/shrink thrashing around a single threshold.

The thresholds above are **design examples**, not mandatory constants or defaults across all libraries.

### Rehash pseudocode

~~~text
rehash(new_capacity):
    old_slots = slots
    slots = array(new_capacity, EMPTY)
    live = 0
    tombstones = 0

    for old_slot in old_slots:
        if old_slot == OCCUPIED:
            insert_without_recursive_rehash(
                old_slot.key, old_slot.value
            )

    assert live == live entry count before rehash
    assert tombstones == 0
~~~

**Memory:** during rehashing, old and new tables may coexist, requiring temporary space proportional to container size. Resetting all m slots and redistributing n entries is linear work across the region processed, not O(1).

**Do not rehash the entire table immediately after every single deletion:** each deletion would become O(m), defeating the purpose of tombstones. Usually one balances **deferring marker cleanup** against **gradually rising probe cost**.

## 13. Not every hash table needs tombstones

Tombstones belong primarily to **open addressing**, where elements can be displaced beyond their initial hash slot and search relies on **probing across slots**. In **separate chaining**, each bucket keeps a collection of entries, e.g., a linked list:

~~~text
Open addressing:

bucket 3 --> [10][17][24][E]   (slots inside the same array)
                      ▲
             Deleting in the middle must keep probe path intact.

Separate chaining:

bucket 3 --> 10 -> 17 -> 24 -> null
                    ▲
             Delete 17 by linking 10 directly to 24.
~~~

With chaining, deleting a located node is usually **updating links in the chain**. No DELETED state is needed inside the **bucket array** to allow finding trailing entries, because lookup follows **next** pointers of surviving nodes. The linked model keeps the path to 24 intact after removing node 17.

Still, **linked-list invariants** must hold: update head, tail, or links as needed. Deleting one node in chaining must not turn the bucket to null if other nodes remain in the chain.

### Is there a way to delete in open addressing without keeping tombstones?

**Yes**, provided it is a **path-restoring deletion algorithm**, not arbitrarily setting EMPTY.

With **linear probing**, some implementations use **backward-shift deletion**: after deleting, inspect subsequent entries in the collision cluster and shift eligible entries toward the gap so each remains reachable from its original hash slot. Deciding which entries may shift depends on **home slot and probe distance**, especially when clusters wrap around buffer ends. Blindly shifting every slot to the right left by one is not always right.

~~~text
Before: [10][17][24][E], all three hash to slot 3
Delete 17:
        [10][H ][24][E]
        [10][24][E ][E]   (24 can shift into slot 4 in this example)

Now find(24) checks 3 then 4, staying correct.
~~~

Variants like **Robin Hood hashing** have specialized probe-distance rules and deletion/shifting schemes. You cannot transplant one probing rule's simple backward-shift algorithm onto every open-addressing hash table.

**Trade-off comparison:** tombstones allow **fast deletion marking once the slot is found**, at the cost of managing markers and rehashing; shifting subsequent entries eliminates markers right away, yet pays work repairing clusters and requires proving probe-invariant preservation.

## 14. Linear, quadratic, and double hashing: which rules must hold?

Tombstones are not unique to linear probing. For any **open addressing** strategy using EMPTY as a stopping point, the algorithm must use the **same probe sequence for insertion, lookup, and deletion**.

### Linear probing

\[
p_j(k)=(h(k)+j)\bmod m.
\]

Every slot along modular wrap-around can be visited; checking **m** steps visits **m positions**. Pros are simplicity and memory locality; con is easily forming **contiguous runs (primary clustering)**.

### Quadratic probing

A general form:

\[
p_j(k)=\bigl(h(k)+c_1j+c_2j^2\bigr)\bmod m.
\]

The probe sequence can reduce certain clustering forms, yet **not every choice of coefficients and m guarantees visiting all m distinct slots**. During design, verify rules and load thresholds so you never hit a situation where EMPTY slots exist elsewhere yet a key's probe chain runs out of usable positions.

### Double hashing

A common form:

\[
p_j(k)=\bigl(h_1(k)+j\cdot h_2(k)\bigr)\bmod m.
\]

To visit all positions when needed, the **step h₂(k)** usually must be **coprime with m** and non-zero modulo m. If the step visits only a subset of slots, probing can repeat a few locations and miss free spots.

In every variant:

- **DELETED** does not terminate search.
- **EMPTY** terminates search only when insertion invariants guarantee no key sits after EMPTY along the same probe sequence.
- **Inserting past tombstones** must check further for duplicate keys.
- **Probe iterations** must be bounded by the finite number of positions in a valid sequence.

**Never swap probing strategies for just one operation.** If `put` uses double hashing while `find` uses linear probing, the two may miss each other even when slot states were recorded properly.

## 15. Logical deletion, clearing references, and memory management

At a slot holding `(key, value)`, there are two distinct state layers:

1. **Does the entry logically belong to the map?** After `delete`, the answer must be **no**.
2. **Does the table still retain references to the old key/value?** If unnecessary, the answer should be **no**.

Tombstones only need **metadata for probing**. In the sample code, the statement:

~~~python
self._slots[index] = _DELETED
~~~

replaced the whole `(key, value)` tuple with a single marker; the slot no longer holds direct references to either old object. If the caller or another container still references them, they stay alive per the language's memory model. **Removing from a map does not mean forcing immediate object destruction.**

Another implementation might use three parallel arrays:

~~~text
states: [EMPTY, OCCUPIED, DELETED, ...]
keys:   [null,  key42,  null,   ...]
values: [null,  obj42,  null,   ...]
~~~

When marking DELETED, **clear the slot's key/value fields** if those fields hold strong references and clearing does not interfere with iterator contracts or relocation mechanisms.

Do not let a tombstone retain large objects just because **state = DELETED** was set. Otherwise **the table no longer exposes the object via its API**, yet the backing storage still retains unnecessary objects, causing **memory retention**.

### Avoid confusing sentinels with valid data

If **None** is used as the EMPTY marker, an entry with **key=None** can be mistaken for an unused slot. Safe options for a general model are:

- Markers **_EMPTY** and **_DELETED** as objects distinct from all valid keys.
- Or storing **state** separately, where key/value are meaningful only when state = OCCUPIED.

**Never use value=None to signify key deletion** if the map allows users to store `None` values. Presence/absence specification must rest on **slot state or key**, not on a return value that can collide with valid data.

## 16. Why does tombstone accumulation degrade performance?

Tombstones increase on each deletion and decrease on overwrite or rehash. Under long **insert → delete → insert → delete** churn, tombstone count can climb sharply while live element count stays nearly flat.

Suppose an application stores active sessions:

~~~text
At a moment in time:
    live sessions    = 1,000
    table capacity   = 8,192
    deleted markers  = 5,000
    EMPTY slots      = 2,192

alpha_live = 1,000 / 8,192 ≈ 0.122
alpha_used = 6,000 / 8,192 ≈ 0.732
~~~

Looking only at **live** suggests plenty of room. Yet unsuccessful lookups must probe right through DELETED instead of stopping there; probe chains can grow substantially longer.

A control policy can track:

- **n**: live entries.
- **t**: tombstones.
- **n + t**: non-EMPTY slots.
- **Average probe steps / miss query percentage** in real workloads.
- **Allocation cost and pause time** due to rehashing.

Then decide to **rehash at the same capacity** when t is large relative to n, or **grow capacity** when n + t itself is too high. When size drops long-term, shrinking below a low threshold can be considered while avoiding expand/shrink oscillation.

### An illustrative policy, not a mandatory formula

~~~text
Before insertion:
    if (live + deleted) / capacity > 0.75:
        if live / capacity < 0.40:
            rehash same capacity   # clear tombstones
        else:
            rehash larger capacity

Once new table is built:
    live = existing entry count
    deleted = 0
~~~

In practice, **pre-/post-insert checks**, guaranteeing at least some EMPTY slots remain, avoiding repeated rehashes, and small-capacity edge thresholds must be designed carefully. A table can **reuse tombstones during insertion itself**, yet that does not replace managing overall probe cost.

## 17. Testing edge cases by invariant

A hash table may pass insert-only tests yet break right after its first deletion. Tests must exercise **sequences of operations**, not just isolated functions.

### Sequence A: delete in the middle of a collision cluster

~~~text
put(10), put(17), put(24)      (m = 7, all hash position 3)
delete(17)
assert contains(24) == true   # Must not stop at slot 4.
assert contains(17) == false
~~~

### Sequence B: insert duplicate key after tombstone

~~~text
put(10), put(17), put(24)
delete(17)
put(24, new_value)

Expected:
    only one key 24
    key 24's value updated
    live count does not increase
    tombstone at 17's slot may still remain
~~~

### Sequence C: marker reuse

~~~text
put(10), put(17), put(24)
delete(17)
put(31)

Expected:
    31 can reclaim the DELETED slot at index 4
    10 and 24 remain findable
    live increases by 1, tombstone decreases by 1
~~~

### Sequence D: no EMPTY left

~~~text
Fill all m slots, then delete every key.
Table contains only DELETED.

find(missing) must finish within at most m probes.
put(new) must reuse a tombstone or perform rehash,
must never loop infinitely.
~~~

### Sequence E: None key/value

~~~text
put(None, None)
contains(None) == true
get(None) == None
delete(None)
contains(None) == false
~~~

For an API where `get` returns None for absent keys, **`get`'s return value alone is not enough** to distinguish the two states; `contains` or a distinct marker is needed.

### Testing against a dict reference model

When testing Section 9's illustrative implementation, you can maintain a **Python dict** as an expected-state oracle. Apply each insert/delete to both the custom map and the dict, then compare:

~~~python
table = TombstoneHashMap(capacity=11)
reference = {}

operations = [
    ("put", 1, "one"),
    ("put", 12, "twelve"),
    ("put", 23, "twenty-three"),
    ("delete", 12),
    ("put", 23, "updated"),
    ("put", 34, "thirty-four"),
    ("delete", 1),
    ("put", 45, "forty-five"),
]

for operation in operations:
    if operation[0] == "put":
        _, key, value = operation
        table.put(key, value)
        reference[key] = value
    else:
        _, key = operation
        table.delete(key)
        del reference[key]

    assert len(table) == len(reference)
    assert table.tombstones >= 0
    assert len(table) + table.tombstones <= table.capacity
    for key, expected in reference.items():
        assert table.contains(key)
        assert table.get(key) == expected

for key in [1, 12, 1000]:
    assert table.contains(key) == (key in reference)
~~~

**Do not compare only a few `get` outputs.** Also check **exact key count, tombstone count, absence of duplicate keys, and finite termination on absent-key lookups**.

### General properties

1. **State counts:** n + t + e = m.
2. **Exact key set:** every key in the reference model is found; every deleted key is absent.
3. **No duplicate keys:** each live key appears in exactly one OCCUPIED slot of the map.
4. **Probe-path invariant:** for a key at pⱼ, no EMPTY lies at pᵢ for i < j.
5. **No retained deleted payload:** DELETED slots hold no references to old key/value pairs in the chosen design.
6. **Finite probing:** all `find`/`put`/`delete` calls finish within the probe-sequence bound, even with no EMPTY slots.
7. **Logical equivalence across rehash:** after rehash, all live key–value pairs remain intact and t = 0.

## 18. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Setting a deleted slot to **EMPTY** | Keys later on the same probe sequence become unreachable | Use DELETED or a valid shift-deletion algorithm |
| Stopping search upon hitting DELETED | Wrongly reports absent | Probe onward past tombstones |
| Inserting immediately at first DELETED | Can create **duplicate keys** if existing key sits further down | Save tombstone, keep probing to catch updates |
| Inserting only at EMPTY, skipping DELETED | Reports full despite reusable slots | After probing and confirming no duplicate key, reuse tombstone |
| Probing until hitting EMPTY | Hangs when table has no EMPTY slots left | Bound probe count and handle full sequence |
| Using None as marker when None is a valid key/value | Confuses data with slot state | Dedicated marker or separate state field |
| Decrementing live yet forgetting to increment tombstones | Wrong stats, broken rehash policy | Update n/t together on every state change |
| Using tombstone yet keeping old key/value | Unintended object retention | Clear old payload and keep only needed metadata |
| Checking only live ratio n/m | Misses tombstone buildup | Also track (n+t)/m and probe cost |
| Rehashing yet copying DELETED too | Fails to clean tombstones | Transfer only OCCUPIED entries |
| Changing hash function/step between insert and lookup | Cannot find inserted keys again | Use identical hash/probe rules |
| Applying chaining deletion to open addressing | Breaks stopping markers and probe paths | Distinguish the two collision strategies |
| Blindly shifting every slot after a gap | Can violate home/probe invariants | Use a proved-correct backward-shift algorithm |

## 19. When to choose tombstones vs. another structure?

| Requirement | Option to consider | Reason |
| --- | --- | --- |
| Open-addressing hash map with frequent lookup/insert/delete | **Tombstones + reuse/rehash policy** | Fast deletion once located while keeping probe paths intact |
| Want to avoid tombstones under linear probing with fitting policy | **Backward-shift deletion** | Shifts eligible entries to repair paths, trading deletion work |
| Already using separate chaining | **Unlink node/entry in bucket** | Paths are maintained by links, no open-addressing DELETED marker needed |
| Key domain is small fixed integers | **Direct-address array / count array** | Direct indexing without hash probe chains |
| Need sorted key iteration and range/bound queries | **Balanced search tree** | Guarantees key order, O(log n) lookup/insert/delete under assumptions |
| Need priority min/max extraction | **Heap / priority queue** | Operations based on priority rather than key lookup |
| Only need membership flags in a dense domain | **Bitset** | Saves memory for many flags, fast bit operations |
| Need FIFO/LIFO | **Queue/stack** | Specifies insertion/removal order, not key lookup |

Tombstones are an **internal implementation detail** of one hash-table design, not a concept map users have to see. When using a language's built-in **dict** or **set**, obey the public API; do not assume current libraries use this exact three-state layout. Runtimes may employ control bytes, different deletion schemes, or different rehashing strategies.

## 20. Design checklist for a hash table with safe deletion

When building an open-addressed hash table yourself, verify in order:

1. **Lock down probing:** linear, quadratic, or double hashing? Does it guarantee visiting needed slots under the load condition?
2. **Define the three states:** EMPTY, OCCUPIED, DELETED. Keep states disjoint from valid key/value domains.
3. **Write the search invariant:** a key at pⱼ must have no EMPTY before it along probe chain P(k).
4. **Design find:** stop at EMPTY, walk past DELETED, compare keys at OCCUPIED, bound step count.
5. **Design put:** remember first tombstone, probe onward for duplicate keys, only then pick the insertion slot.
6. **Design delete:** locate matching key, clear payload, mark tombstone, update live and deleted counts.
7. **Design resize/rehash:** base on live, tombstones, used-slot ratio, and latency goals; reinsert only OCCUPIED entries.
8. **Test collision/delete/reinsert sequences:** include keys beyond deleted slots, duplicate keys, and tables with zero EMPTY slots.
9. **Check performance:** measure probe counts on hits/misses and rehash latency under realistic workloads.

### Self-check questions

1. With an m = 7 table, h(k) = k mod 7, and keys 10, 17, 24, why does deleting 17 and setting its slot to EMPTY make `find(24)` return the wrong answer?
2. During lookup, why does **EMPTY** allow stopping while **DELETED** does not?
3. State the invariant "no EMPTY before a live key on its probe path" in words or notation.
4. Why must inserting a new key not stop immediately at the first tombstone?
5. After deleting 17 from a table holding 10, 17, 24, what must **put(24, new_value)** modify?
6. With capacity = 10, live = 3, and tombstones = 6, compute **alpha_live** and **alpha_used**. Which ratio better warns of miss-lookup probing cost?
7. Why must `find` enforce a step bound even when the table does not contain the target key?
8. If every slot is DELETED, does the table still have room to insert a new key? What must the algorithm do?
9. When rehashing, should tombstones be copied into the new table? Why?
10. Why does deletion in separate chaining usually not require open-addressing-style tombstones?
11. Can backward-shift deletion replace tombstones in every probing strategy? Explain.
12. Why can setting DELETED while keeping references to the old payload waste memory?

**Key takeaway:** in an open-addressed hash table, **EMPTY means end of probe path**, whereas **DELETED only means the slot has no live entry yet probing must continue**. Arbitrarily setting a once-occupied slot to EMPTY can make keys lying further along a collision chain **unreachable**. Tombstones protect the search invariant, yet insertion must probe far enough to avoid duplicate keys and the table must have policies for **marker reuse, probe bounds, and rehashing** to control performance. The core is not memorizing the word DELETED, but **preserving the exact same probing rule across all lookups, insertions, and deletions**.
