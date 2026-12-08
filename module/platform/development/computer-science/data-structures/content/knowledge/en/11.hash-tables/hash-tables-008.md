# Quadratic Probing, Double Hashing, and Conditions to Visit Necessary Positions

In the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, a hash table is a popular choice for implementing sets and key → value maps. For fast lookup, we compute a position from the key; yet two distinct keys can easily hash to the same slot. When implementing a hash table via **open addressing**, the system must choose **subsequent slots to try** according to a probe sequence.

This lesson examines two methods in depth:

- **Quadratic probing:** trial positions are determined by a quadratic expression in the probe attempt number.
- **Double hashing:** uses a secondary hash function to determine the step size between trial positions.

The central question is not only "how do we compute the next index?" but: **Are the generated indices genuinely distinct enough, can they reach a needed slot, and do they let us conclude accurately that a key does not exist?**

We will establish algorithm invariants, prove conditions on **slot count `m`**, **step size**, and **load factor `α`**, explain **tombstones** on deletion, analyze time/memory, and illustrate with Python code. This knowledge helps you choose among hash tables, arrays, linked lists, stacks, queues, trees, heaps, and graphs based on which operations must be fast and practical constraints.

## 1. Slots, buckets, keys, and probing in an open-addressed hash table

An open-addressed hash table has `m` slots. Each `(key, value)` pair is stored **directly inside a slot of the table**, rather than allocating a separate linked list per bucket as in *separate chaining*.

A slot can be in one of three states:

| State | Meaning | Behavior when searching for a key |
|---|---|---|
| **EMPTY** | Slot has never held an element participating in a probe sequence since the table was rebuilt. | Can conclude the key is absent when this is the first such slot seen along a valid search chain. |
| **OCCUPIED(k, v)** | Slot currently holds key `k` and value `v`. | If the key equals the target, succeed; otherwise, continue probing. |
| **DELETED** (*tombstone*) | Slot once held data that was deleted, keeping a marker so search paths are not broken. | Do not stop; keep probing, yet the slot can be reused when inserting a new key. |

Let `h_1(k)` be the initial hash position of key `k`, with:

\[
0 \le h_1(k) < m.
\]

If slot `h_1(k)` is already occupied by another key, we must check the next slot. A **probing function** is written generally as:

\[
p(k,i)\in\{0,1,\ldots,m-1\},\qquad i=0,1,2,\ldots
\]

Here `i` denotes the `(i+1)`-th attempt, since `i=0` represents the first attempt. A common convention is `p(k,0)=h_1(k)`.

**Search invariant:** if key `k` is in the table, searching for `k` must reproduce the **exact sequence of positions** used when inserting it and must not stop before the slot holding `k`.

**Uniqueness invariant:** two pairs with equal keys must not coexist as two independent entries in a map.

**Placement invariant:** an existing entry may only sit at a slot on that key's own probe sequence, computed under the current slot count and formula.

### 1.1. Load factor and usable slots

Let `n` be the number of slots holding valid pairs and `m` the number of slots in the table. The **load factor** is:

\[
\alpha=\frac{n}{m}.
\]

With open addressing, storage requires `n\le m`, i.e., `\alpha\le1`; however, a nearly full table can require very many probes and some methods cannot reach every slot.

If there are `d` tombstones, distinguish:

- **Active load:** `n/m`, counting OCCUPIED slots.
- **Ever-used ratio:** `(n+d)/m`, affecting the likelihood of hitting EMPTY and probe length of unsuccessful searches.

A table with few keys yet very many tombstones can still probe slowly. Practical implementations may need to **rehash** to purge deletion markers even when `n/m` is small.

## 2. Why does the probing formula govern correctness?

Suppose a table has 11 slots and only three are occupied. If the probing formula reaches only **a subset** of slots and that entire subset is full, the algorithm may **fail to insert** a new key even though plenty of empty slots exist elsewhere.

Conceptual diagram:

```text
Index:   0  1  2  3  4  5  6  7  8  9  10
Slot:   [-][-][X][X][-][-][X][-][-][-][-]
               ↑  ↑        ↑
A sequence might repeat only the positions marked X.
Other slots stay empty yet are never tried.
```

Therefore, distinguish:

1. **Number of actually empty slots** across the whole table.
2. **Number of distinct slots the probe sequence can visit**.
3. **Probing order** used consistently across `insert`, `find`, and `delete`.
4. **Termination conditions:** found the key, hit a valid EMPTY, or exhausted enough steps to know no new suitable slot exists.

A formula generating valid indices in `[0,m)` **is not enough** to ensure it visits every index. Proving coverage is a major part of designing open addressing.

## 3. Reference: linear probing

Before analyzing quadratic and double hashing, recall **linear probing**:

\[
p(k,i)=(h_1(k)+i)\bmod m.
\]

Example `m=7` and `h_1(k)=4`:

```text
i:       0  1  2  3  4  5  6
p(k,i):  4  5  6  0  1  2  3
```

In the first `m` attempts, every index appears **exactly once** because adding `0,1,\ldots,m-1` modulo `m` visits all residues. This is a **full cycle**, regardless of whether `m` is prime.

A common drawback is **primary clustering**: contiguous runs of occupied slots tend to grow as keys hash into the same run.

Quadratic probing and double hashing seek to alter the path across slots to alleviate certain clustering effects. In return, we must manage **cycles and coverage conditions** more carefully.

## 4. Quadratic probing: general formula

A common form of quadratic probing is:

\[
p(k,i)=\big(h_1(k)+c_1i+c_2i^2\big)\bmod m,
\]

with constants `c_1` and `c_2` chosen per the table's policy. `i` starts at 0.

The simple case often used in lessons is:

\[
p(k,i)=\big(h_1(k)+i^2\big)\bmod m.
\]

The step between consecutive trial indices is not constant:

```text
i          = 0, 1, 2, 3, 4, 5, ...
i²         = 0, 1, 4, 9, 16, 25, ...
p(k, i)    = (h1 + i²) mod m
```

Because `i²` grows fast before modulo, the probe path is not a contiguous linear block. However, **you must not infer that the path necessarily visits all `m` slots**.

### 4.1. Concrete example with `m=11`

Suppose `m=11` and `h_1(k)=2`. Compute step by step:

| `i` | `i²` | `i² mod 11` | `p(k,i)=(2+i²) mod 11` |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 2 |
| 1 | 1 | 1 | 3 |
| 2 | 4 | 4 | 6 |
| 3 | 9 | 9 | 0 |
| 4 | 16 | 5 | 7 |
| 5 | 25 | 3 | 5 |
| 6 | 36 | 3 | 5 — **repeats** |
| 7 | 49 | 5 | 7 — repeats |
| 8 | 64 | 9 | 0 — repeats |
| 9 | 81 | 4 | 6 — repeats |
| 10 | 100 | 1 | 3 — repeats |

Across `11` attempts, there are only **6 distinct positions**:

```text
2 → 3 → 6 → 0 → 7 → 5 → 5 → 7 → 0 → 6 → 3 → ...

Slots that never appear: 1, 4, 8, 9, 10.
```

If six different keys all with `h_1(k)=2` already occupy slots `2,3,6,0,7,5`, then **a seventh key with the same start cannot be inserted** with this formula, even though **5 empty slots** remain in the table.

This is a direct counterexample to the claim "if bucket count is prime, every quadratic probing automatically visits the whole table". With the `i²` formula, **primality only lets us prove a specific coverage bound**, not a full cycle.

### 4.2. Why does `i²` modulo an odd prime cover only about half the positions?

Let `p` be an **odd prime**. Consider the values:

\[
0^2,1^2,2^2,\ldots,\left(\frac{p-1}{2}\right)^2\pmod p.
\]

They are **pairwise distinct**. Proof:

If `i² ≡ j² (mod p)` with `0\le i<j\le (p-1)/2`, then:

\[
p\mid (j^2-i^2)=(j-i)(j+i).
\]

Since `p` is prime, `p` must divide `j-i` or `j+i`. Yet:

```text
0 < j-i < p
0 < j+i <= p-1
```

which is impossible. Hence there are exactly **`(p+1)/2` distinct square residues** modulo `p`, including 0.

For the remaining `i`, `(p-i)^2 ≡ i^2 (mod p)`, so they only regenerate already-seen values. Since adding `h_1(k)` merely shifts positions modulo `p`, the sequence:

\[
(h_1(k)+i^2)\bmod p
\]

also visits only **`(p+1)/2` distinct slots**, not `p` slots.

### 4.3. Condition guaranteeing an unoccupied slot is found

Set `m=p` an odd prime, using `p(k,i)=(h_1(k)+i^2)\bmod p`. Each key has at least `(p+1)/2` distinct positions within its first `(p+1)/2` probes.

If before insertion **the whole table has at most `(p-1)/2` OCCUPIED slots**, then among the positions tried by the new key, **at least one slot is not OCCUPIED**. Hence insertion can use an EMPTY slot or a reusable tombstone.

This is commonly phrased as needing to keep the **load factor below 1/2** for this scheme:

\[
\alpha=\frac{n}{p}<\frac12.
\]

Watch the precondition: the conclusion relies on **the count of slots holding valid entries**, assuming tombstones can be properly reused. If an implementation **does not reuse tombstones**, deletion markers could still cause operations to fail despite low `n/p`.

Once live entries exceed half the table, we are no longer guaranteed to find a usable slot **in every key's probe chain**, even if many total empty slots remain across the table.

**Do not generalize this condition to arbitrary `(c_1,c_2,m)`.** The proof above applies to the specific `h_1+i²` formula with odd prime `p`. Formulas with different coefficients must be analyzed individually.

### 4.4. What if `m` is not prime?

For example, `m=8` with `i²`:

```text
i:            0 1 2 3 4 5 6 7
i² mod 8:     0 1 4 1 0 1 4 1
```

Only three offsets `0,1,4` are generated. With `h_1=2`, the only distinct positions are `2,3,6`. Once those three slots are taken, inserting another key with the same home fails despite five empty slots remaining.

Thus, the choice of `m` directly affects the formula's cycle. One cannot change table size arbitrarily and keep the same coverage assumptions.

## 5. A quadratic variant that can visit the entire table

Not **every** quadratic probing scheme visits only half the table. One special formula uses **triangular numbers**:

\[
T_i=\frac{i(i+1)}{2},
\qquad
p(k,i)=\big(h_1(k)+T_i\big)\bmod m.
\]

If we choose `m=2^r` with `r\ge1`, the values `T_0,T_1,\ldots,T_{m-1}` modulo `m` are **pairwise distinct**. Thus this formula can visit **all `m` slots before repeating**, i.e., it has a full cycle.

Example `m=8`:

| `i` | `T_i = i(i+1)/2` | `T_i mod 8` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 3 | 3 |
| 3 | 6 | 6 |
| 4 | 10 | 2 |
| 5 | 15 | 7 |
| 6 | 21 | 5 |
| 7 | 28 | 4 |

The sequence of offsets is:

```text
0 → 1 → 3 → 6 → 2 → 7 → 5 → 4
```

All eight offsets are distinct. Adding the same `h_1` modulo 8 simply permutes these slots, so every key can reach all eight slots.

### 5.1. Sketch of the mathematical reason

Consider `0\le i<j<m=2^r`. The difference between two triangular numbers is:

\[
T_j-T_i=\frac{(j-i)(i+j+1)}{2}.
\]

The two integers `j-i` and `i+j+1` have **opposite parity**:

- If `j-i` is even, `i+j+1` is odd. Dividing the product by 2 leaves an exponent of 2 **strictly less than `r`**, because `0<j-i<2^r`.
- If `j-i` is odd, `i+j+1` is even, and `0<i+j+1<2^{r+1}`. Dividing by 2 leaves **fewer than `r` factors of 2**.

Therefore, `T_j-T_i` is not divisible by `2^r`, so `T_i` and `T_j` are not congruent modulo `m`. They form `m` distinct offsets.

**Key point:** this is a guarantee of the **pair of formula and table size** `(T_i, m=2^r)`. Do not use this result to claim `i² mod 2^r` also has a full cycle, or that every quadratic polynomial has a full cycle.

### 5.2. Coverage guarantee does not mean consistently good performance

Having a full cycle lets the algorithm reach an empty slot **whenever one exists**, provided it is permitted to probe up to `m` positions without a faulty stopping rule. However, when load approaches 1, probe counts can grow huge. A well-designed table still needs a **load threshold and rehashing strategy** to maintain desired performance.

## 6. Double hashing: using a second step function

**Double hashing** combines two functions:

\[
p(k,i)=\big(h_1(k)+i\cdot h_2(k)\big)\bmod m.
\]

Where:

- `h_1(k)` selects the starting point.
- `h_2(k)` selects the **step size** between consecutive probes.
- `i=0,1,\ldots` is the probe attempt index.
- `h_2(k)` must be non-zero modulo `m`, otherwise the index never changes.

Example with `m=11`, `h_1(k)=2`, and `h_2(k)=4`:

```text
i:       0   1   2   3   4   5   6   7   8   9  10
p(k,i):  2   6  10   3   7   0   4   8   1   5   9
```

This sequence visits all **11 slots** before returning to position 2.

Unlike linear probing with step 1 for all keys, double hashing lets two keys with the same `h_1` yet different `h_2` follow **two different probe paths**, reducing the secondary clustering seen in some other methods.

### 6.1. Cycle length theorem: `m / gcd(h_2(k), m)`

Let `d=h_2(k)`. After `t` steps, the sequence returns to its start when:

\[
t\,d\equiv0\pmod m.
\]

The smallest positive integer `t` satisfying this is:

\[
L=\frac{m}{\gcd(d,m)}.
\]

Therefore, the **number of distinct positions in one double-hashing cycle** is:

\[
\boxed{\text{cycle length}=\frac{m}{\gcd(h_2(k),m)}}.
\]

To visit **all `m` slots**, it is necessary and sufficient that:

\[
\boxed{\gcd(h_2(k),m)=1}.
\]

The two numbers `h_2(k)` and `m` are then called **coprime**.

### 6.2. Counterexample: table has empty slots yet step size fails

Choose `m=12`, `h_1(k)=1`, and `h_2(k)=4`:

```text
p(k,0) = 1
p(k,1) = 5
p(k,2) = 9
p(k,3) = 1  ← repeats
```

Since `gcd(4,12)=4`, the cycle has only `12/4=3` positions. Once slots `1,5,9` are full, a new key cannot be inserted via this sequence even though **9 other slots remain empty**.

Switch to `h_2(k)=5`:

```text
gcd(5,12) = 1

1 → 6 → 11 → 4 → 9 → 2 → 7 → 0 → 5 → 10 → 3 → 8
```

All 12 slots are visited before repeating. Changing only the step from 4 to 5 completely changes **coverage**.

### 6.3. Ways to choose table size and step function

**Option 1 — `m` is prime:**

Choose prime `m>2` and design:

\[
h_2(k)=1+\big(h_{\text{secondary}}(k)\bmod(m-1)\big).
\]

Then `h_2(k)` always lies in `\{1,\ldots,m-1\}`. Because `m` is prime, every such step is coprime with `m`. Every key's probe sequence therefore spans **all `m` positions**.

**Option 2 — `m=2^r`:**

Ensure `h_2(k)` is **odd** in `[1,m-1]`. An odd number is always coprime with any power of 2, guaranteeing a full cycle.

**Option 3 — Arbitrary `m`:**

Compute `gcd(d,m)` and accept only step sizes `d` with `gcd(d,m)=1`. However, step generation must be deterministic and stable, not newly randomized on each lookup.

**Never pick `h_2(k)=0` modulo `m`.** Then every `p(k,i)` equals `h_1(k)`, and the sequence visits only a single slot.

### 6.4. Both functions must be consistent

For a key that has not been deleted or rehashed, `h_1(k)` and `h_2(k)` must yield the same results across lookup, insertion, and deletion. You cannot pick a fresh random step **on each `get`**: a key inserted along an earlier probe path might never be found.

When **rehashing** to a new slot count `m'`, both starting slot and step size can change, so **each key must be reinserted** into a valid slot of the new table.

At the same time, if two keys compare equal under `==`, hashing rules must be consistent with equality. Mutating properties that determine hashes while an object serves as a key can break lookups.

## 7. Side-by-side comparison of the two methods

| Criterion | Quadratic `h_1+i²` | Quadratic `h_1+T_i`, `m=2^r` | Double hashing |
|---|---|---|---|
| Formula | `(h_1+i²) mod m` | `(h_1+i(i+1)/2) mod m` | `(h_1+i\,h_2) mod m` |
| Coverage condition | For odd prime `m=p`: only `(p+1)/2` distinct slots. | Visits all `m` slots when `m` is a power of 2. | Visits all `m` slots **iff `gcd(h_2,m)=1`**. |
| Guaranteed insertion condition | For odd prime `p` and OCCUPIED `<p/2`, a usable slot (EMPTY or DELETED) exists. | If a free/reusable slot exists, reachable within `m` probes. | Same if step is coprime with `m`. |
| Keys sharing `h_1` | Follow same position sequence with shared coefficients. | Follow same position sequence with shared formula. | Can follow different sequences if `h_2` differs. |
| Clustering risk | Subject to **secondary clustering** from shared start. | Also possible due to identical sequence for same `h_1`. | Can reduce secondary clustering if secondary hash spreads well. |
| Risk of early cycle repeat | Yes, even when table still has many empty slots. | No within first `m` steps under valid condition. | No within first `m` steps when `gcd=1`. |
| Parameters to verify | `m` and quadratic coefficients. | Pair `m=2^r` and `T_i`. | `m` and step `h_2(k)` for **every key**. |

**Neither method automatically achieves O(1) worst-case across all data.** Coverage guarantees prevent logical failure from short cycles; performance still depends on load, hash quality, key distribution, tombstones, and cache cost.

### 7.1. Secondary clustering is not collision

- **Collision:** two keys share `h_1`, or a probe path hits a slot holding another key.
- **Secondary clustering:** multiple keys share the same starting point and follow the **same trial sequence**, causing insertions/accesses to contend on the same positions.
- **Primary clustering:** contiguous runs of occupied slots as in linear probing can grow as keys hash near those runs.

Double hashing does not eliminate all collisions. It alters the probing rule so keys avoid walking the exact same path when secondary steps differ.

## 8. Insertion, lookup, deletion: shared invariants to uphold

### 8.1. Looking up a key

A valid lookup performs:

```text
find(key):
    for i from 0 to probe_limit:
        idx = p(key, i)
        if table[idx] == EMPTY:
            return NOT_FOUND
        if table[idx] == DELETED:
            continue
        if table[idx].key == key:
            return table[idx].value
    return NOT_FOUND
```

Stopping at EMPTY is valid **if insertion originally placed keys at the first usable position along the same sequence**, and deletion **did not turn an intermediate used slot into EMPTY**.

If the formula has a short cycle, the algorithm must also bound probe iterations; it must never loop forever just because empty slots remain elsewhere unreachable.

### 8.2. Insertion and value update

A safe version when tombstones exist:

1. Compute sequence `p(key,i)`.
2. Remember the **first DELETED position** along the sequence, if any.
3. If an OCCUPIED slot has key equal to `key`: **update value**, do not create a duplicate key.
4. If EMPTY is hit: conclude key absent, insert at the remembered DELETED slot or at that EMPTY slot.
5. If the full cycle is probed without hitting EMPTY: can use the remembered DELETED slot; if no usable slot exists, must **rehash/grow** or report failure.

Never insert immediately into the first tombstone while **skipping the search for a duplicate key behind it**: that can create two records for the same key and break the map invariant.

### 8.3. Why must deletion leave a tombstone?

Suppose three distinct keys share `h_1=2`, using quadratic probing `i²` with `m=11`:

```text
Key A at slot 2, key B at slot 3, key C at slot 6.

Search sequence for C:
2 (A) → 3 (B) → 6 (C).
```

If we delete B and set **slot 3 to EMPTY**, looking up C hits EMPTY at slot 3 and may return **not found**, even though C remains at slot 6.

Instead, set slot 3 to **DELETED**:

```text
2 (A) → 3 (DELETED) → 6 (C)
          ↑
       keep probing
```

Now searching for C still succeeds. When inserting a new key, slot 3 can be reused after verifying no duplicate key sits further ahead.

Some open-addressing implementations use **shift/relocation deletion** instead of tombstones, yet must prove search paths remain valid after deletion. One cannot arbitrarily adopt a "delete sets slot empty" rule.

### 8.4. When should you rehash?

Several situations:

- Load factor is about to exceed the threshold designed for the probe sequence (e.g., under 1/2 for `i²` modulo prime).
- Table is nearly full so probe counts surge despite having a full cycle.
- Too many tombstones force unsuccessful lookups to pass many DELETED slots.
- Size `m` changes, so sequences `p(k,i)` also change.

Rehashing must **reinsert each active entry** into the new table using the appropriate formula; never blindly copy old slots to the same positions. Also discard obsolete tombstones.

## 9. Python implementation illustrating both strategies

The example below builds an open-addressed map supporting two modes:

- `"quadratic"`: `(h_1+i²) mod p`, table has odd prime `p` and keeps load under 1/2 before insertion.
- `"double"`: `(h_1+i\,h_2) mod p`, uses `h_2` in `[1,p-1]` to guarantee `gcd(h_2,p)=1`.

To keep capacity-growth policy simple, both modes use a threshold **no higher than roughly half** the slots. For double hashing with a full cycle, this threshold is a performance choice of the example, **not a mathematical requirement** to insert while empty slots remain.

### 9.1. Complete code

```python
_EMPTY = object()
_DELETED = object()


def prime_at_least(number: int) -> int:
    """Return a prime >= max(3, number)."""
    candidate = max(3, number)
    while True:
        divisor = 2
        prime = True
        while divisor * divisor <= candidate:
            if candidate % divisor == 0:
                prime = False
                break
            divisor += 1
        if prime:
            return candidate
        candidate += 1


class OpenAddressingMap:
    def __init__(self, strategy: str = "quadratic", capacity: int = 11):
        if strategy not in ("quadratic", "double"):
            raise ValueError("strategy must be 'quadratic' or 'double'")
        self.strategy = strategy
        self._slots = [_EMPTY] * prime_at_least(capacity)
        self._size = 0
        self._deleted = 0

    def _indices(self, key):
        m = len(self._slots)
        start = hash(key) % m

        if self.strategy == "quadratic":
            for i in range(m):
                yield (start + i * i) % m
        else:
            # m is prime; step in [1, m-1], so gcd(step,m)=1.
            step = 1 + hash((key, "secondary")) % (m - 1)
            for i in range(m):
                yield (start + i * step) % m

    def _locate(self, key):
        """Return (index, found). index may be None if no slot is usable."""
        first_deleted = None

        for index in self._indices(key):
            entry = self._slots[index]

            if entry is _EMPTY:
                # If a tombstone was seen earlier, it can be reused.
                if first_deleted is not None:
                    return first_deleted, False
                return index, False

            if entry is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            existing_key, _ = entry
            if existing_key == key:
                return index, True

        # Exhausted probe limit: checked for duplicates before reusing tombstone.
        return first_deleted, False

    def _rehash(self, proposed_capacity: int):
        old_entries = [
            entry
            for entry in self._slots
            if entry is not _EMPTY and entry is not _DELETED
        ]

        self._slots = [_EMPTY] * prime_at_least(proposed_capacity)
        self._size = 0
        self._deleted = 0

        for key, value in old_entries:
            index, found = self._locate(key)
            assert index is not None and not found
            self._slots[index] = (key, value)
            self._size += 1

    def put(self, key, value):
        index, found = self._locate(key)
        if found:
            self._slots[index] = (key, value)
            return

        # For odd p, prevent active entries from reaching p/2.
        # Also avoids table overload / excessive probe steps.
        if 2 * (self._size + 1) >= len(self._slots):
            self._rehash(2 * len(self._slots) + 1)
            index, found = self._locate(key)

        if index is None:
            # Guard in case probing rule changes in the future.
            self._rehash(2 * len(self._slots) + 1)
            index, found = self._locate(key)
            if index is None:
                raise RuntimeError("Could not find valid insertion slot")

        if self._slots[index] is _DELETED:
            self._deleted -= 1

        self._slots[index] = (key, value)
        self._size += 1

    def get(self, key):
        index, found = self._locate(key)
        if not found:
            raise KeyError(key)
        return self._slots[index][1]

    def contains_key(self, key):
        _, found = self._locate(key)
        return found

    def discard(self, key):
        index, found = self._locate(key)
        if not found:
            return False

        self._slots[index] = _DELETED
        self._size -= 1
        self._deleted += 1
        return True

    def items(self):
        for entry in self._slots:
            if entry is not _EMPTY and entry is not _DELETED:
                yield entry

    def __len__(self):
        return self._size
```

**Notable design points:**

1. `_EMPTY` and `_DELETED` are two **separate sentinels**, compared by identity `is`. Thus `None` keys or `None` values remain valid.
2. `_locate` must scan past DELETED to check for existing keys before choosing an insertion slot.
3. For quadratic `i²` on a table with odd prime `p`, the code grows the table before a new insert could reach roughly half capacity.
4. For double hashing, `step` is always non-zero and coprime with `m`.
5. `_indices` is bounded to `m` steps so **no infinite loop** occurs, even when quadratic indices repeat.
6. During rehash, keys are reinserted using the **new table's probing function**; old tombstones are not carried over.
7. This is an educational implementation, providing no guarantees on concurrency, rollback if a custom key's `hash`/`__eq__` raises, or protection against intentionally colliding inputs.

### 9.2. Testing collisions, deletion, and reinsertion

To force multiple distinct keys to share the **same hash code**, define a key type as follows:

```python
class CollidingKey:
    def __init__(self, number):
        self.number = number

    def __hash__(self):
        return 17  # All keys intentionally share a hash.

    def __eq__(self, other):
        return (
            isinstance(other, CollidingKey)
            and self.number == other.number
        )


for strategy in ("quadratic", "double"):
    table = OpenAddressingMap(strategy, capacity=11)

    for i in range(12):
        table.put(CollidingKey(i), i * 10)

    assert len(table) == 12
    assert all(table.get(CollidingKey(i)) == i * 10
               for i in range(12))

    # Update equal key without duplicating.
    table.put(CollidingKey(4), 999)
    assert table.get(CollidingKey(4)) == 999
    assert len(table) == 12

    # Delete via tombstone, then reinsert equal key.
    assert table.discard(CollidingKey(4))
    assert not table.contains_key(CollidingKey(4))
    table.put(CollidingKey(4), 444)
    assert table.get(CollidingKey(4)) == 444
    assert len(table) == 12

    assert sorted(k.number for k, value in table.items()) == list(range(12))
```

In this test, keys with the same hash yet different `number` values must still be stored **independently**. Thanks to `__eq__`, updating `CollidingKey(4)` does not create a second copy of key 4. Rehashing runs once enough keys are added.

A secondary hash derived from the same object hash code can still generate the **same step size** for keys intentionally sharing a hash. That does not break correctness of double hashing because the step remains coprime with `m`, though it can reduce clustering avoidance. Distinguish **cycle guarantee** from **distribution quality of the second hash function**.

### 9.3. A short experiment on distinct position counts

```python
from math import gcd


def quadratic_positions(home, m):
    return [(home + i * i) % m for i in range(m)]


def triangular_positions(home, m):
    return [(home + i * (i + 1) // 2) % m for i in range(m)]


def double_hash_positions(home, step, m):
    return [(home + i * step) % m for i in range(m)]


assert len(set(quadratic_positions(2, 11))) == 6
assert len(set(quadratic_positions(2, 8))) == 3
assert len(set(triangular_positions(2, 8))) == 8

assert len(set(double_hash_positions(1, 4, 12))) == 3
assert len(set(double_hash_positions(1, 5, 12))) == 12

for step in range(1, 12):
    assert len(set(double_hash_positions(0, step, 12))) == 12 // gcd(step, 12)
```

These checks verify only **finite examples**. General guarantees must rely on mathematical proof or corresponding theorems, not merely a few test cases.

## 10. Hit, miss, and bounding the step count

A hash table can run very fast when finding a key early yet slow down when a key is absent.

### 10.1. Successful lookup

If a key lies at the `r`-th probe, search must check the preceding slots along the same sequence to reach the key's position. With few collisions and controlled load, `r` is typically small. Yet worst case can still span a large fraction of `m`.

### 10.2. Unsuccessful lookup

Upon hitting **EMPTY** along a valid sequence, we can stop because if the key had ever been inserted under that rule and not deleted, it would lie **before** the first EMPTY slot.

However, if the probe path contains many tombstones, searching must continue. With a table full of deletion markers, checking an absent key can require nearly the full **probe cycle**. Thus do not use only OCCUPIED load to predict unsuccessful probe counts.

### 10.3. Loop bounds are mandatory

With `m` slots, a safe implementation typically caps a sequence at `m` probe attempts. If the formula has a full cycle, `m` attempts suffice to examine every slot. For non-full-cycle quadratic `i²`, `m` attempts **do not increase coverage** once values start repeating, yet the cap still prevents infinite loops.

An optimized version can stop when detecting **a return to an already-seen position or cycle repeat**, provided one proves the stopping rule does not skip unvisited slots. For `i²`, a single duplicate position appearing at some step does not automatically mean every subsequent step merely repeats the entire prior sequence; so do not arbitrarily stop on the very first duplicate without analyzing the formula.

### 10.4. Time bounds

In a model where one hash evaluation and one slot check take O(1):

| Operation | With good distribution and controlled load | Worst case |
|---|---|---|
| `find/get` | Usually O(1) expected, under probe-sequence distribution assumptions. | O(m), i.e., O(n) if `m=Θ(n)`. |
| `put` without rehash | Usually O(1) expected. | O(m), or failure if sequence reaches no free slot and no handling policy exists. |
| `delete` via tombstone | Key-search cost, usually O(1) expected. | O(m). |
| Rehash whole table | Not a constant-time operation. | O(n+m') in initializing `m'` slots and reinserting `n` entries, if total probe work is controlled; can be higher with bad hashing. |
| Table memory | O(m) slots, plus metadata. | O(m); during rehash both old and new tables may coexist. |

**Note:** "O(1) expected" requires appropriate assumptions on the hash function and load level; having a full cycle alone does not prove concrete expectations. Especially under high load or collision-inducing keys, performance can degrade sharply. Geometric capacity rehashing amortizes expansion cost across many insertions, yet does not eliminate bad-collision risk.

## 11. Parameter and strategy considerations

### 11.1. When using `i²` modulo a prime

- Use an **odd prime** `p`.
- Recognize the sequence has only `(p+1)/2` distinct positions.
- Keep OCCUPIED load under roughly **1/2** and handle tombstones properly to guarantee an insertion slot.
- Rehash when load must increase, even if many empty slots are visible outside a key's probe sequence.
- Do not switch from `p=11` to `m=8` while keeping the same position-count conclusions.

### 11.2. When using triangular numbers with a power-of-2 table

- Choose `m=2^r`.
- Use **exactly** `T_i=i(i+1)/2`; do not casually swap in `i²`.
- Can rely on a full cycle to reach every slot.
- Must still manage load and tombstones so performance does not degrade.

### 11.3. When using double hashing

- Ensure `h_2(k) \not\equiv 0 \pmod m`.
- Ensure `\gcd(h_2(k),m)=1` for **all valid keys**.
- Pick prime size with step in `[1,m-1]`, or power-of-2 table with an **odd** step.
- Use a stable, well-distributed secondary hash function; avoid giving all keys the same home and step if reducing clustering is the goal.
- Rehash keys when changing `m`; never mechanically reuse old indices.

### 11.4. Comparing with chaining and other structures

**Separate chaining** can store a linked list or small array in each bucket. It avoids "probe sequence cannot reach free slots" issues like open addressing, yet long buckets still slow lookups and allocating extra nodes/buckets incurs overhead.

**Balanced search trees** support O(log n) worst-case lookup/insert/delete under an ordering relation, suitable for sorted key iteration or range queries. Hash tables usually excel at exact key lookup with low expected cost, yet do not inherently provide order.

**Sorted arrays** give O(log n) binary search and efficient range queries for read-heavy data; mid-array inserts/deletes are usually O(n) due to shifting.

**Stacks, queues, and heaps** provide specialized access disciplines (LIFO, FIFO, priority) and do not directly replace `get(key)`. In **graphs**, hash tables or hash sets commonly track visited vertices and ID → vertex mappings; hash quality directly affects traversal cost.

## 12. Common mistakes

1. **Assuming quadratic probing with a prime always has a full cycle.** `i² mod p` generates only `(p+1)/2` distinct positions for odd prime `p`.
2. **Reusing a formula after resizing the table without checking cycle length.** `i² mod 8` yields only three distinct offsets, very different from `i² mod 11`.
3. **Picking a double-hashing step of 0.** Every attempt re-probes the home slot, resolving no collisions.
4. **Failing to check `gcd(step,m)`.** If the greatest common divisor exceeds 1, cycle length is only `m/gcd` and may skip most of the table.
5. **Using a power-of-2 table with an even step size.** Even steps are not coprime with `2^r`, preventing a full cycle.
6. **Confusing "full cycle" with "O(1) worst-case lookup/insert".** Being able to visit all slots does not mean few probes at high load.
7. **Ignoring load threshold for `i²`.** May fail to find a usable slot even with many EMPTY slots outside the sequence.
8. **Deleting by immediately setting EMPTY.** Can break search paths to keys behind the deleted slot; tombstones or a valid deletion algorithm are required.
9. **Inserting immediately upon seeing a tombstone without checking further for duplicates.** Can create two entries for the same key.
10. **Omitting a bound on probe attempts.** Short-cycle formulas loop forever if no reachable slot is usable.
11. **Changing `h_2` between insertion and lookup.** Query sequence mismatches insertion sequence, making keys "vanish".
12. **Copying old slots in place on resize.** When `m` changes, both home slots and steps/offsets modulo `m` change; must rehash.
13. **Ignoring tombstone count.** A table with very few live entries yet many deletion markers can still have slow misses.
14. **Equating equal hashes with equal keys.** Collisions still require equality checks; equality/hash must be consistent.
15. **Citing expected Big-O without stating assumptions.** Hash distribution and key objects govern practical performance; adversarial input can cause heavy collisions.
16. **Forgetting integer overflow bounds when computing `i²` or `i \cdot step`.** In fixed-width integer languages, safe modular arithmetic is needed to avoid overflow corrupting indices.

## 13. Self-check

**Question 1.** In an `m=11` table, quadratic probing uses `p(k,i)=(2+i²) mod 11`. What are the first six indices?

**Answer:** `2,3,6,0,7,5`. The next attempt `i=6` returns to `5`; the entire sequence has only six distinct positions.

**Question 2.** Why can an `m=11` table with `h_1+i²` run out of insertion spots even with five empty slots remaining?

**Answer:** Each key only visits the six positions on its own sequence. Once all six are occupied, the remaining slots are unreachable by that formula.

**Question 3.** With odd prime `m=p`, how many distinct slots does `h_1+i²` guarantee at minimum?

**Answer:** Exactly `(p+1)/2` distinct slots across all modulo `p` steps. Six slots for `p=11`.

**Question 4.** Which load condition ensures insertion finds a usable slot under `h_1+i² mod p`?

**Answer:** When `p` is an odd prime and OCCUPIED slots before insertion are fewer than `p/2`, at least one of the `(p+1)/2` distinct positions is not OCCUPIED. Implementation must reuse tombstones properly.

**Question 5.** Which offsets does the triangular-number sequence `i(i+1)/2` modulo 8 produce from `i=0` to 7?

**Answer:** `0,1,3,6,2,7,5,4` — all eight values, giving a full cycle on an `m=8` table.

**Question 6.** With double hashing, `m=12` and `step=4`, how many slots are in a cycle?

**Answer:** `12/gcd(4,12)=12/4=3` slots. If home is 1, the sequence is `1,5,9` and repeats.

**Question 7.** If `m=16`, does step `d=7` have a full cycle? What about `d=6`?

**Answer:** `gcd(7,16)=1` so `d=7` visits all 16 slots. `gcd(6,16)=2` so `d=6` visits only `16/2=8` slots.

**Question 8.** If prime `m=13` and `h_2(k)=1+(g(k) mod 12)`, is a full cycle guaranteed?

**Answer:** Yes, because `h_2(k)` lies in `1..12`, all of which are coprime with 13. The sequence has length 13, though average probe steps still depend on hash distribution.

**Question 9.** Why must deleting a slot in the middle of a probe chain not turn it straight to EMPTY?

**Answer:** Another key lying farther down could be missed by searches, because lookups stop immediately upon seeing EMPTY. Use tombstones or a deletion mechanism preserving probe-chain invariants.

**Question 10.** When insertion encounters a tombstone before a key equal to the key being inserted, what must happen?

**Answer:** Continue scanning slots past the tombstone. If the key already exists, update the value at that slot; only reuse the tombstone after confirming no duplicate key sits in the sequence per the search rule.

**Question 11.** Why do two keys sharing `h_1` in quadratic probing follow the same probe path, whereas double hashing can differ?

**Answer:** With a quadratic formula sharing coefficients, the path depends only on `h_1` and `i`. Double hashing also depends on `h_2(k)`, so two keys with different steps try slots in different orders.

**Question 12.** Why is ensuring `gcd(step,m)=1` insufficient to conclude all hash map operations are O(1) in the worst case?

**Answer:** That condition only ensures every slot can be visited; it does not prevent many collisions, high load, tombstones, or very long probe paths. Worst case can still probe O(m) slots.

## Key takeaways

- In **open addressing**, insert and search must use the **same probe sequence**, maintain EMPTY/OCCUPIED/DELETED states, and enforce finite stopping conditions.
- With **quadratic probing `h_1+i² mod p`**, `p` an odd prime, the sequence has only **`(p+1)/2` distinct positions**. Keeping active load under **1/2** guarantees finding a usable insertion slot, with proper tombstone handling.
- With the **triangular-number formula `h_1+i(i+1)/2 mod 2^r`**, offsets visit all **`2^r` slots** before repeating. Formula and table size must go together.
- With **double hashing**, cycle length is **`m/gcd(h_2(k),m)`**. Achieving a full cycle requires **`gcd(h_2(k),m)=1`** for all keys.
- **Reachability of all slots does not imply consistently fast performance.** Load factor, hash quality, tombstones, rehashing policy, and time/memory complexity must be evaluated for the actual workload.
