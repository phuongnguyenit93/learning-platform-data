# Expected, Amortized, and Worst-Case Cost

A **hash table** is often introduced with the phrase **"lookup, insertion, and deletion in O(1)"**. This rule of thumb helps when selecting data structures, yet dropping the accompanying conditions easily causes misunderstandings. A lookup can traverse many colliding keys; an insertion can allocate a larger table and redistribute thousands of entries; a long string key can take time to hash even when a bucket holds only one element.

Three analytical lenses must be kept distinct:

- **Expected**: weighted average under an explicitly stated probabilistic model, usually regarding hash distribution or keys.
- **Amortized**: total cost over a sequence of operations; one very expensive operation can be offset by many cheap ones.
- **Worst-case**: upper bound for the hardest scenario within the model's scope; one cannot restrict attention to favorable inputs.

This lesson belongs to the **Hash Tables** chapter of the data structures course. Distinguishing these guarantees helps choose among hash tables, arrays, balanced search trees, queues, stacks, and other structures based on **invariants, operations, time, and memory**, rather than an out-of-context O(1) label.

## Learning objectives

After this lesson, you will be able to:

1. Properly distinguish **expected** O(1) from **amortized** O(1) and **worst-case** O(n).
2. Explain how **load factor** \(\alpha=n/m\), hash functions, and collisions affect lookup cost.
3. Prove the expected bound for **separate chaining** using collision indicator variables.
4. Understand why **open addressing** depends strongly on load factor, probing rules, and tombstone state.
5. Prove that **exponential table expansion** takes O(1) amortized cost per insertion under suitable assumptions.
6. State proper limits of O(1) claims, including long keys, adversarial keys, deletion, rehashing, and strict-latency tasks.
7. Read and verify a simple Python implementation and pick structures suited to real requirements.

## 1. Identify the exact quantity being measured

Suppose a hash table stores `n` key–value pairs in `m` buckets or slots. Define:

\[
n=\text{stored entries},\qquad
m=\text{allocated buckets/slots},\qquad
\alpha=\frac{n}{m}.
\]

`\alpha` is the **load factor**.

- With **separate chaining**, a bucket can hold multiple entries, so `\alpha` can exceed 1.
- With **open addressing** storing each entry directly in one slot, we normally need `n < m` to keep empty slots; many implementations keep `\alpha` below a threshold strictly less than 1.
- When deleting via *tombstones*, the number of slots not usable as never-used markers can exceed `n`. Looking only at `\alpha=n/m` may understate probing cost.

Beyond `n` and `m`, there are:

- `L`: key length scanned to compute hash or compare equality, in the units the function operates on.
- `b`: number of entries in a bucket inspected during one chained lookup.
- `p`: number of slots or probes visited during one open-addressed lookup.

A lookup is not just `index = hash(key) % m`. It must also hash, locate candidates, and **check key equality**.

```mermaid
flowchart LR
    K["Key to look up"] --> H["Compute hash code"]
    H --> I["Compute bucket index"]
    I --> C["Handle collision / probe"]
    C --> E["Compare keys"]
    E --> R["Return result"]
```

Therefore, whenever documentation says "O(1) lookup", the first questions must be: **are hashing and equality already treated as O(1), and what is assumed about collision count?**

## 2. Expected, amortized, and worst-case are three different statements

### 2.1. Expected time: average over a random source

Expected cost has the form:

\[
\mathbb{E}[T]=\sum_{\omega}\Pr(\omega)\,T(\omega).
\]

`\omega` is an outcome of a well-defined random experiment: e.g., picking a hash function at random from a family, or drawing keys from a probability distribution.

For instance, **fix the key set** while choosing a hash function randomly from a family with suitable distribution properties. Then `T` is a random variable induced by the hash choice. If the expected number of entries checked in a bucket is small, we can say lookup is **expected O(1)** with controlled load factor.

**Do not interpret "expected" as simply running a program many times and averaging, regardless of input and hash.** If every run uses the same weak hash on the same collision-inducing keys, empirical average cost can still be huge.

### 2.2. Amortized time: dividing total cost across an operation sequence

Given a sequence of `q` operations with actual costs `c_1,\ldots,c_q`, amortized analysis proves:

\[
\sum_{i=1}^{q}c_i=O(q)
\]

within a specified model and operation scope. Then the **amortized** cost is O(1) per operation.

Operations need not be random. For example, if a table doubles its bucket count, occasionally an insertion costs Θ(n) because it must **redistribute** n entries; yet if each phase contains enough cheap insertions, total redistribution cost across n insertions stays O(n).

### 2.3. Worst-case time: hardest case of a single operation

A chained table can encounter **n distinct keys in the same bucket**. When looking up the last key in the bucket or an absent key, it may have to compare **n entries**:

\[
T_{\text{lookup,worst}}(n)=\Theta(n)
\]

if each hash and key comparison takes constant time. Growing bucket counts does not necessarily help if **all keys still collide**.

With open addressing, a single probe sequence can touch **Θ(m) slots** in the worst case; if the table maintains `m=\Theta(n)`, that is also Θ(n).

### Comparison table

| Lens | Describes | Needs probability? | Allows an occasional operation > O(1)? |
|---|---|---|---|
| **Expected** | Average cost under a probabilistic model | **Yes**, must define random source | **Yes** |
| **Amortized** | Total cost over an operation sequence | **Not required** | **Yes** |
| **Worst-case** | Maximum cost within scope | **No** | If worst-case O(1) is required, **no** |

**Expected and amortized are not mutually exclusive.** A new-key insertion can be **expected and amortized** O(1) when jointly accounting for random collisions and periodic rehashing, while **worst-case cost of a single call** remains O(n).

## 3. Why can chained lookup be expected O(1)?

**Separate chaining** keeps a chain of entries in each bucket. Lookup workflow:

1. Compute `h(key)`.
2. Map hash to bucket index.
3. Traverse entries in that bucket.
4. Check key equality to find the matching entry.

```text
m = 8 buckets

0: []
1: [("a", 10)] -> [("i", 20)] -> [("q", 30)]
2: []
3: [("z", 40)]
4: []
5: []
6: []
7: []

Looking up "q" may have to compare 3 keys in bucket 1.
```

In this example, `b=3` for bucket 1. If most buckets have only a few entries, scan cost is small. Yet we need a **probabilistic assumption** to establish that mathematically.

### Uniform distribution hashing assumption

At an introductory level, assume each key maps fairly evenly to one of `m` buckets; for distinct keys, the probability of landing in the same bucket is around `1/m`. More rigorous models can use a **universal hash family** and randomness in choosing the function.

Let the queried key be `x`, with `n` stored keys. For each stored key `k_j`, define the indicator variable:

\[
I_j=
\begin{cases}
1,& \text{if }k_j\text{ shares a bucket with }x,\\
0,& \text{otherwise}.
\end{cases}
\]

By assumption:

\[
\mathbb{E}[I_j]=\Pr(I_j=1)\le\frac{1}{m}.
\]

The number of candidates to check in the bucket is:

\[
X=\sum_{j=1}^{n} I_j.
\]

By **linearity of expectation**:

\[
\mathbb{E}[X]
=\sum_{j=1}^{n}\mathbb{E}[I_j]
\le\frac{n}{m}=\alpha.
\]

We do not need the `I_j` variables to be fully mutually independent to apply linearity of expectation; only a suitable pairwise collision probability bound is needed.

Counting a few constant steps to access the bucket, an unsuccessful lookup has expected cost:

\[
\boxed{O(1+\alpha)}
\]

**after** computing the hash code and treating key comparison as constant cost. Successful lookups have an expected bound of the same order O(1+`\alpha`) under suitable distribution and query-selection assumptions.

Keeping load factor `\alpha ≤ C` for a constant `C` yields:

\[
\boxed{\mathbb{E}[T_{\text{lookup}}]=O(1).}
\]

Only this justifies the remark "hash table lookup is constant on average".

### What happens if the assumption fails?

If every key maps to the same bucket, the element count in that bucket is `n`:

```text
bucket 0: [k1] -> [k2] -> [k3] -> ... -> [kn]
bucket 1: []
...
bucket m-1: []
```

Looking up a key at the end of the chain or an absent key can take Θ(n), even when `\alpha=n/m` is tiny. **A low load factor cannot save a hash function with concentrated collisions.**

## 4. Hits, misses, and key comparisons

The two lookup outcomes differ in constant factors:

- **Unsuccessful lookup:** normally must inspect all candidates in the bucket before concluding the key is absent.
- **Successful lookup:** can stop upon finding the matching key; entries inspected depend on the key's position in the chain.

Under uniform distribution and searching a list bucket, both typically have O(1+`\alpha`) expected cost, yet **not necessarily the same exact comparison count**.

Beyond candidate count, **per-comparison cost** can be large. If keys are strings of length `L`, two strings with a long shared prefix can inspect Θ(L) characters before diverging. Some tables cache each entry's hash code to skip entries with mismatched hashes quickly; yet **equal hash codes do not prove equal keys**.

Example:

```python
class ConstantHash:
    def __init__(self, value: str) -> None:
        self.value = value

    def __hash__(self) -> int:
        return 0  # Intentionally collides all keys.

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, ConstantHash)
            and self.value == other.value
        )


a = ConstantHash("A")
b = ConstantHash("B")

assert a != b
assert hash(a) == hash(b)

d = {a: 10, b: 20}
assert d[a] == 10
assert d[b] == 20
```

This snippet only illustrates that two distinct keys can **share a hash** yet still be stored as two entries. It is **not a performance benchmark** of Python `dict` or a detailed guarantee about internal probe counts.

## 5. Open addressing: load factor changes probe steps

In **open addressing**, `(key, value)` pairs live directly inside table slots. If the first hashed slot is occupied by another key, the table tries subsequent slots using a rule such as **linear probing**, **quadratic probing**, or **double hashing**.

```text
m = 8

slot 0: empty
slot 1: key A         <- initial index for both A and B
slot 2: key B         <- B placed after probing to slot 2
slot 3: empty
...
```

Here cost also depends on **probe-sequence length** `p`. As the table fills, empty slots grow scarce and probe steps tend to rise.

### Expected bounds in the idealized uniform hashing model

With load factor `0 < \alpha < 1` and the idealized **uniform hashing** assumption for probe sequences, standard bounds are:

- Expected probes for an **unsuccessful lookup**:

\[
\mathbb{E}[P_{\text{unsuccessful}}]\le\frac{1}{1-\alpha}.
\]

- Expected probes for a **successful lookup** in the standard model:

\[
\mathbb{E}[P_{\text{successful}}]
\le \frac{1}{\alpha}\ln\frac{1}{1-\alpha}.
\]

These formulas describe an idealized probing model, **not exact guarantees for every probing scheme**, and do not automatically hold for tables containing many tombstones.

| Load factor \(\alpha\) | Miss probe bound \(1/(1-\alpha)\) | Hit probe bound \(\ln(1/(1-\alpha))/\alpha\) |
|---:|---:|---:|
| 0.50 | 2.00 | approx. 1.39 |
| 0.75 | 4.00 | approx. 1.85 |
| 0.90 | 10.00 | approx. 2.56 |

As `\alpha` nears 1, the miss lookup bound rises steeply. Hence many open-addressing tables proactively **expand before filling completely**.

**Important:** linear probing suffers from **primary clustering**; actual outcomes can be worse than the idealized uniform probing model. Probing strategy, hash function, deletion handling, and cache layout strongly influence cost. Do not attach uniform-hashing formulas to every library merely because it uses open addressing.

### Worst case of probing

A key may pass Θ(m) slots before being found or confirmed absent. If `m=Θ(n)`, that is Θ(n); if the table keeps many tombstones or far more allocated slots than current entries, a bound in `m` describes it more accurately than one in `n`.

## 6. Table expansion: why can one insertion be Θ(n)?

Suppose a chained table starts with 4 buckets and the expansion rule is:

> If adding a new key makes load factor exceed `3/4`, **double the bucket count** and redistribute existing entries.

With capacity `m=4`, after 3 entries load is `3/4`. To insert the fourth entry, the table grows from 4 to 8 buckets, redistributing 3 old entries. At capacity 8, inserting the seventh entry makes projected load exceed `3/4`; the table doubles to 16 and redistributes 6 old entries.

```text
Entries before resize:       3       6       12       24      ...
Capacity before resize:      4       8       16       32      ...
Capacity after resize:       8      16       32       64      ...
```

One resize can require:

1. Allocating a new bucket array of size proportional to `m`.
2. Scanning `n` old entries and computing buckets for the new capacity.
3. Placing each entry into its new bucket.
4. Replacing old storage with new storage and updating metadata.

With `n=Θ(m)` at the resize threshold, if each entry has a cached hash or hashing takes O(1), building the new table and redistributing costs **Θ(n)**. Thus an insertion triggering resize is **not O(1) in the worst case**.

In open addressing, entries also must be placed along probe paths for the new capacity. Concrete techniques and constants differ, yet expansion is never free.

## 7. Proof of O(1) amortized cost for exponential resizing

Suppose we perform `N` **new-key insertions**, starting from a small table, without deletions, under these assumptions:

- Each time capacity hits the threshold, it grows by a **constant factor strictly greater than 1**, e.g., doubling.
- The table keeps load in a suitable range, triggering each resize when there are Θ(m) entries at capacity `m`.
- Initializing buckets and moving **each entry** takes O(1) in our model (hashes may be cached).
- We isolate **reallocation/redistribution cost**, setting aside collision cost during slot finding.

Pre-resize capacities are:

\[
m_0,\ 2m_0,\ 4m_0,\ldots,2^r m_0.
\]

Each round's cost is proportional to current capacity, since entry count at the threshold is proportional to capacity. Total:

\[
C_{\text{resize}}(N)
=O(m_0+2m_0+4m_0+\cdots+2^r m_0).
\]

This is a geometric series:

\[
m_0(1+2+\cdots+2^r)
=m_0(2^{r+1}-1)
=O(2^r m_0).
\]

Because the last resize can only happen after inserting Θ(\(2^r m_0\)) entries, we have \(2^r m_0=O(N)\). Therefore:

\[
\boxed{C_{\text{resize}}(N)=O(N).}
\]

If each normal insertion outside resizing takes O(1) in our model, total insertion and redistribution cost is:

\[
T(N)=O(N)+O(N)=O(N).
\]

Dividing by insertion count:

\[
\boxed{\text{Amortized redistribution cost per insertion}=O(1).}
\]

### "Prepayment" argument

Between any two consecutive doublings there must be Θ(m) new insertions. Each insertion can be charged a **constant credit** to pay for the next resize, which relocates Θ(m) entries. Cheap insertions prepay for the expensive one.

Just like dynamic array doubling, this is a bound on **total cost**. It **does not promise** the insertion that triggers a resize finishes in constant time.

### Warning on hash computation cost

If hash codes are not stored, they must be **recomputed from keys** during redistribution. For a key of length `L_j`, moving one entry can take O(\(L_j\)), no longer O(1). The O(1) amortized bound for **moving an entry** above holds only when per-entry processing is treated as constant.

Similarly, concluding **total insertion time is O(N)** also assumes collision handling during each insertion costs O(1) appropriately. If every key piles into one bucket, duplicate-checking scans on new insertions add up to Θ(\(N^2\)) **even though the resize portion alone stays O(N)**.

## 8. Two independent guarantees that can combine

We can picture total cost of an insert operation as:

\[
c_i
=c_{\text{hash},i}
+c_{\text{collision},i}
+c_{\text{resize},i}
+c_{\text{bookkeeping},i}.
\]

Each term has its own analysis:

| Component | Condition for low cost | Appropriate guarantee |
|---|---|---|
| Key hash computation | Bounded key length, or safely cached hash code | O(1) per key; for string length L typically O(L). |
| Locating bucket/probe | Good hash distribution, controlled load factor | **O(1) expected** in entry count. |
| Redistribution on resize | Capacity grows by constant factor; each entry moves at bounded cost | **O(1) amortized** over new-insertion sequences. |
| One lookup on adversarial keys | Heavy collisions, no worst-case defense | **O(n)** chaining or **O(m)** probing can occur. |
| One insert right at resize trigger | Must relocate many entries | **Θ(n)** resize work in that call. |

When **both** suitable key/hash distribution **and** exponential resizing hold, one can deduce a sequence of N new-key insertions takes **total expected time O(N)** in an O(1) hash/equality model. Briefly, operation cost can be **O(1) expected amortized**.

Yet that is **not** O(1) worst-case for individual calls, nor is it independent of hashing and key types.

### A contrasting example

Suppose `N=1000` keys, load factor kept under 0.75:

- **Well-distributed case:** buckets stay mostly short; inserts/lookups are usually fast, total resize work spreads over many insertions.
- **All-keys-same-hash case:** even as the table grows huge, every entry sits in one chain; each new insertion must scan the lengthening chain for duplicates, costing Θ(\(N^2\)) total key comparisons in a duplicate-checking chained implementation.

**Resizing fixes an overfull table on average; it cannot fix a hash function that sends every key to the same bucket.**

## 9. Python example: separately measuring collisions and resize work

To observe without relying on `dict` internals, let us build a **teaching** hash table for integer keys. The hash function is intentionally simple:

\[
h(k)=k,\quad index(k)=k\bmod m.
\]

Python returns non-negative indices when taking modulo positive `m`, even for negative integer keys. This function **does not protect against adversarial inputs**; it helps generate predictable collisions.

```python
class IntChainedMap:
    """Illustrative chained table; do not use in place of production dict."""

    def __init__(self, initial_capacity: int = 4) -> None:
        if initial_capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets: list[list[tuple[int, int]]] = [
            [] for _ in range(initial_capacity)
        ]
        self._size = 0
        self.resize_moves = 0  # Counts only entries moved during resize.

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    def _index(self, key: int) -> int:
        return key % self.capacity

    def _grow(self) -> None:
        old = self._buckets
        self._buckets = [[] for _ in range(2 * len(old))]

        for bucket in old:
            for key, value in bucket:
                self._buckets[self._index(key)].append((key, value))
                self.resize_moves += 1

        # Logical key count unchanged.
        # No equality check needed when moving entries already known unique.

    def put(self, key: int, value: int) -> None:
        bucket = self._buckets[self._index(key)]

        # Update value if key already exists.
        for pos, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[pos] = (key, value)
                return

        # Only expand before inserting a genuinely new key.
        if 4 * (self._size + 1) > 3 * self.capacity:
            self._grow()
            bucket = self._buckets[self._index(key)]

        bucket.append((key, value))
        self._size += 1

    def get_with_checks(self, key: int) -> tuple[int, int]:
        """Return (value, key_comparison_count); raise if key absent."""
        checks = 0
        for stored_key, value in self._buckets[self._index(key)]:
            checks += 1
            if stored_key == key:
                return value, checks
        raise KeyError(key)

    def remove(self, key: int) -> int:
        bucket = self._buckets[self._index(key)]
        for pos, (stored_key, value) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(pos)
                self._size -= 1
                return value
        raise KeyError(key)

    def max_chain_length(self) -> int:
        return max(len(bucket) for bucket in self._buckets)


table = IntChainedMap(initial_capacity=4)

# Three distinct keys share bucket 0 when m=4.
for k in (0, 4, 8):
    table.put(k, k + 100)

assert table.capacity == 4
assert table.max_chain_length() == 3
assert table.get_with_checks(8) == (108, 3)

# Inserting 4th entry triggers resize 4 -> 8.
table.put(12, 112)
assert table.capacity == 8
assert table.resize_moves == 3   # 3 old entries moved.

# Updating existing key neither increases size nor resizes.
table.put(4, 400)
assert len(table) == 4
assert table.get_with_checks(4)[0] == 400

# Second resize 8 -> 16 upon inserting 7th entry.
for k in (16, 20, 24):
    table.put(k, k + 100)

assert table.capacity == 16
assert table.resize_moves == 9  # 3 + 6
assert len(table) == 7

assert table.remove(0) == 100
assert len(table) == 6
```

### Reading the results accurately

The illustrative code shows:

- At `m=4`, keys `0, 4, 8` share a bucket even though they are distinct keys; looking up `8` compares 3 entries.
- When adding the fourth key, the table moves 3 entries into 8 buckets. **That insertion paid extra resize work.**
- When adding the seventh key, the table moves 6 entries. Total entries moved across two resizes is `3+6=9`, consistent with geometric growth.
- `resize_moves` counts only **entry moves due to table expansion**, not CPU time, comparisons, list allocations, or hashing cost.

The example uses integer keys with identity hashing, **not** statistical proof of uniform distribution. Investigating expected assumptions requires specifying key/hash distributions, running many trials, and checking collision characteristics. Per lesson goals, this code explains mechanics rather than acting as a benchmark suite.

## 10. Worst-case isn't just collisions: keys, resizing, and deletion

### Long keys

For string keys of length `L`, first-time hash computation normally scans O(L) input units. In a chained table with n keys in one bucket and each key comparison scanning Θ(L) characters, a worst-case lookup can take:

\[
O(L+nL)=O(nL)
\]

in a model comparing strings with long shared prefixes. If hashes are cached and keys permit fast equality rejection, real cost can differ; **the concrete operations must be specified**.

### Resizing

Even with zero collisions, an insertion triggering expansion can take Θ(n) to build new buckets and redistribute n entries. This is not hidden by saying "average O(1)".

### Deletion in chaining

Finding the key to delete usually must locate the matching entry in the bucket, taking O(1+`\alpha`) expected under suitable assumptions and O(n) worst case. If buckets are implemented as **Python lists**, `pop(i)` in the middle may shift remaining bucket elements. With a linked list and a pointer to the predecessor, unlinking is O(1), yet finding the predecessor can still take O(b).

### Deletion in open addressing

If deleting a slot marks it **never used**, lookups for keys farther down the same probe path can stop early and fail. Implementations use:

- **Tombstones:** mark deleted slots to keep probe paths intact for lookup; inserts can reuse them by rule.
- **Backward-shift deletion** or specialized relocation mechanisms: reorganize remaining entries per probing-strategy invariants.
- **Table rebuild:** purge tombstones or compact upon hitting thresholds.

Accumulated tombstones raise probe cost even after `n` drops. Performance evaluations must therefore track occupied/tombstone slots, not just `\alpha=n/m`.

## 11. Table shrinking, oscillation, and amortized cost

After many deletions, a table can keep far more capacity than needed. Without shrinking, memory usage depends on **peak historical entries**, not current entries.

Yet shrinking too eagerly causes trouble too. Suppose whenever load dips just under a threshold, capacity halves, and right afterward one insertion pushes it past the expansion threshold. If thresholds sit too close, the table can **grow – shrink – grow** around the same entry count, redistributing repeatedly.

A policy with **threshold hysteresis** uses:

- An upper load threshold to **expand**.
- A **significantly lower** load threshold to shrink or clean the table.
- A minimum capacity floor to avoid endless shrinking.

The gap between thresholds forces many cheap operations between expensive redistributions, enabling a valid amortized proof. **Do not casually claim every hash table is O(1) amortized under mixed inserts and deletes** without checking resize policy, tombstones, moved data, and operation contracts.

## 12. Adversaries and reliability of expected guarantees

Assuming a hash function distributes well can fit normal data, yet offers no automatic defense against **crafted inputs**. If an adversary generates many keys landing in the same bucket, it can cause **hash-flooding**: lookups/inserts get costly, and inserting n keys can total Θ(\(n^2\)) in chaining that scans long chains.

Mitigations vary by system:

- **Random/secret-seeded hashing** so external collisions are hard to predict. This lowers risk rather than proving elimination of the worst case.
- **Strong hashing for practical key sets** and suitable load factors.
- **Limits on key counts, key lengths, resources, or request rates** from untrusted sources.
- **Bucket structures with better worst-case bounds**, such as switching crowded buckets to balanced trees if keys support ordering and the runtime implements it.
- **Monitoring probe depths and bucket lengths** to detect abnormal distributions.

In chaining, if a bucket converts to a balanced tree and keys have an appropriate total order, searching a crowded bucket can drop to O(log n) instead of O(n), though conversion has overhead and **not every runtime does this**.

### When strict latency is required

A control program with hard deadlines cannot rely solely on "expected O(1) lookup" or "amortized O(1) insert". There remain:

- Very long probes on collisions.
- Insertions triggering O(n) resizes.
- Runtime allocation, deallocation, or GC pause costs.

If **predictable worst-case bounds** are required, consider O(log n) balanced trees, fixed-capacity structures with explicit overflow policies, or incremental-growth hash table variants with fitting guarantees. Distinguish **algorithmic bounds** from real hardware runtime guarantees.

## 13. Reading complexity tables accurately

For keys with O(1) hash and equality, and m maintained proportional to n at reasonable load:

| Operation | Separate chaining: expected | Separate chaining: worst case | Notes |
|---|---|---|---|
| Lookup present key | O(1) | O(n) | Good distribution vs. all keys in one bucket. |
| Lookup absent key | O(1) | O(n) | May have to inspect the entire bucket chain. |
| Insert new key, no resize | O(1) | O(n) if scanning long bucket for duplicates | If API allows inserting known-new entries without duplicate check, link prepend can be O(1). |
| Update existing key | O(1) | O(n) | Must locate matching key. |
| Delete by key | O(1) | O(n) | Excluding separate bucket-container costs. |
| Insert triggering resize | Not O(1) for that call | O(n) for resize, plus collision cost | Resize is batch work. |
| Resizes across N new inserts | O(1) **amortized** for redistribution alone | A single resize stays Θ(n) | Assumes O(1) per-entry move and exponential m growth. |

With **open addressing**, under good probing and low load factor, lookup/insert/delete can have **O(1) expected** cost; a single operation can reach Θ(m) probes. Deletion cost and tombstones must be evaluated per concrete design.

Note that an "O(1) expected" column and an "O(n) worst-case" column can be **simultaneously true** for the same operation. They do not contradict because they answer two different questions.

### Compared to other data structures

| Structure | Key/index lookup | Notable properties |
|---|---|---|
| **Array** | O(1) once valid index is known | No hashing needed; hard to look up arbitrary keys without an index map. |
| **Hash table** | Usually O(1) expected by key | Does not preserve key sort order; depends on distribution and load. |
| **Balanced binary search tree** | O(log n) worst case with O(1) comparisons | Supports ordering, min/max, and range queries. |
| **Linked list** | O(n) when searching by key | Insert/delete at a known node can be O(1); not directly suited for fast lookup. |
| **Trie** | Proportional to key length L and edge representation | Great for prefixes with suitable trie design; structural metadata memory. |

There is no "fastest" choice for every problem. If good expected lookup suffices, hash tables are usually strong. If **ordering** or **clear worst-case bounds** are required, balanced trees may fit better.

## 14. Practical analysis checklist

When reading a hash-table performance claim or reviewing a design, inspect step by step:

1. **Which operation?** Lookup, insert, update, delete, enumerate, resize, or clear?
2. **Which key model?** Integers, long strings, objects with custom hash? How costly are hash and equality?
3. **Which hash function?** Does it distribute well for the workload? Can an adversary choose keys?
4. **How are collisions resolved?** Chaining, open addressing, which probing, tombstones, or treeified buckets?
5. **How is load factor bounded?** How many buckets; when does it grow/shrink/clean?
6. **Is the claim expected, amortized, or worst-case?** Never swap one guarantee for another.
7. **Are there hard worst-case latency or RAM budgets?** Can long resize pauses be tolerated?
8. **Are multiple threads mutating concurrently?** Thread safety and atomic redistribution per API are separate concerns.
9. **Are sorted order or range queries needed?** If so, a plain hash table may be unsuitable.

A hash table performing well on a small, random dataset may not keep the same quality when load climbs, key distribution shifts, or an actor submits crafted keys.

## 15. Common misconceptions

1. **"Hash tables are always O(1)."** No: O(1) is usually **expected**, conditioned on hash/equality and load; worst case can be O(n).
2. **"Amortized O(1) means 99% of calls take O(1)."** No: amortized is a total-cost bound, not a percentage or probability.
3. **"Expected O(1) means every key set is fast."** No: distribution assumptions need not hold for malicious keys.
4. **"Doubling buckets eliminates all collisions."** No: keys sharing a hash can still land in the same bucket.
5. **"A single insert is always O(1) thanks to amortized resizing."** No: the resize call itself can be Θ(n).
6. **"Hashing a long string is O(1) because the output is only 64 bits."** No: producing the code may read Θ(L) characters.
7. **"Low load factor guarantees fast lookup."** No: if the hash sends every key to one bucket, chaining can still take Θ(n).
8. **"Open addressing obeys uniform-hashing bounds for all linear probing."** No: linear probing has clustering and real probes differ from idealized assumptions.
9. **"Deleting just resets the slot to empty."** In open addressing, bad deletion can break probe paths; tombstones or valid shifting are needed.
10. **"Tombstones don't affect complexity."** Many tombstones lengthen probe sequences even when n is small.
11. **"Expected O(1) lookup and amortized O(1) resize are the same proof."** No: one relies on probability distributions, the other on total redistribution work.
12. **"Average benchmarks can prove worst-case bounds."** No: benchmarks are finite observations, not proofs over all inputs.
13. **"Same hash means same key."** No: equality must be checked; collisions are valid.
14. **"Mutating a key after insertion is harmless."** If a key's hash/equality changes while stored, lookup can fail.
15. **"Runtime hash codes work as persistent identifiers."** Avoid, as hashes can collide or vary across processes/versions.

## 16. Self-check exercises

**Question 1.** Explain in one sentence each **expected O(1)**, **amortized O(1)**, and **worst-case O(1)**. Can one operation be expected O(1) and worst-case O(n) at the same time?

**Question 2.** A chained table holds `n=120` keys in `m=160` buckets. What is the load factor? Assuming each other key shares the queried key's bucket with probability `1/m`, roughly how many colliding candidates are expected?

**Question 3.** A chained table has 100 keys, all sharing the same hash. For an absent-key lookup with O(1) comparisons, what is the complexity? Does growing from 128 to 256 buckets necessarily improve things?

**Question 4.** In the uniform-hashing open-addressing model, if `\alpha=0.9`, what is the expected probe bound for an **unsuccessful** lookup? What if `\alpha=0.5`?

**Question 5.** A table has capacity 4 and doubles when a new key pushes load over 0.75. When inserting 13 distinct keys sequentially, which expansions occur, and how many old entries total are moved (excluding bucket allocation)?

**Question 6.** Why is total resize cost O(N) across N new insertions even though one insertion can still cost Θ(N)?

**Question 7.** If hashing a string key takes O(L) and equality can also take O(L), why must the claim "O(1) lookup" carry extra qualifications?

**Question 8.** An open-addressing table has m=1000 slots, only n=100 entries left, yet most slots were once used and hold tombstones. Why can we not rely on `\alpha=0.1` alone to guarantee few probes?

**Question 9.** Give an example of a hash-table implementation with **amortized O(1) resize per entry**, yet total time to insert N keys is still O(\(N^2\)).

**Question 10.** An application needs range queries `[a,b]` with an O(log n) worst-case guarantee for point lookups. Should you choose a standard hash table or a balanced search tree? Why?

**Question 11.** If a system accepts keys from untrusted users, list at least three ways to mitigate hash-flooding risk. Does choosing a randomized hash turn the worst case into absolute O(1)?

### Answer hints

1. **Expected:** average under a defined probabilistic model. **Amortized:** total cost over a sequence divided by operation count. **Worst-case:** bound for the hardest scenario. Yes, expected O(1) and worst-case O(n) can both be true simultaneously.
2. `\alpha=120/160=0.75`. Under the assumption, other keys in the bucket have expectation around `n/m=0.75` (or near `(n-1)/m` if the queried key is already stored).
3. Unsuccessful lookup must inspect up to 100 keys, i.e., Θ(n). Growing buckets may not help if all keys' hashes still map to one bucket.
4. For `\alpha=0.9`: bound `1/(1-0.9)=10` probes. For `\alpha=0.5`: bound 2 probes, under the idealized uniform-hashing model.
5. Expands `4→8` before adding the 4th key (moves 3 entries), `8→16` before the 7th key (moves 6 entries), `16→32` before the 13th key (moves 12 entries). Total entries moved `3+6+12=21`.
6. Because resizes grow exponentially, total work from small to large rounds is O(N). Yet the final round can still move Θ(N) entries **in a single call**.
7. Each hash calculation or full key comparison can read Θ(L) data. "O(1) lookup" is usually stated in entry count assuming constant-cost key operations, or accounting for O(L) separately.
8. Tombstones can force the algorithm to probe past many slots before hitting a never-used slot; n/m does not capture tombstone count or cluster lengths. Tables need cleanup/rebuilding per suitable policy.
9. All N keys intentionally share the same hash and are inserted with chaining that checks duplicates down a lengthening chain: total comparisons `1+2+\cdots+(N-1)=Θ(N²)`, even though doubling redistribution alone is O(N).
10. A **balanced search tree** fits better because it preserves order, supports O(log n) worst-case lookup, and range queries can start right at the boundary. Hash tables do not naturally preserve key order.
11. E.g., secret/randomized-seeded hashing, input or resource caps, monitoring overly long buckets, switching crowded buckets to better-bounded structures. **No**: randomization changes probabilistic/risk models without completely erasing worst-case inputs.

## Key takeaway

A hash table can have **expected O(1) lookup** when keys are well-hashed/spread and load factor is controlled; **amortized O(1) expansion cost per new insert** when capacity grows exponentially; and simultaneously **worst-case O(n) lookup** in chaining or **worst-case O(m) probes** in open addressing.

These three statements **do not contradict**. They measure different dimensions: **collision distribution**, **total redistribution work**, and **the hardest single scenario**. When choosing a hash table for a real problem, include key hashing/equality costs, examine collision resolution, deletion, resizing, latency, and input trust — never turn "O(1)" into an unconditional promise.
