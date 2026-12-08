# Perfect Hashing for Static Key Sets

An ordinary hash table maps keys to slots in an array, yet multiple keys may want to use the same slot. In that situation, the structure must resolve **collisions** via chaining, probing, or another mechanism. If **the entire key set is known in advance and does not change**, we can construct a hash function tailored specifically to that key set so that **no two keys in the set map to the same slot**. That is the idea behind **perfect hashing**.

In the **Hash Table Variants** chapter of the data structures module, this lesson moves from the mathematical definition to representation and construction via **two-level FKS perfect hashing**, then analyzes invariants, time/space complexity, and practical limitations. This topic connects with maps, hash tables, arrays, search trees, and data index design.

After this lesson, you will be able to:

1. Distinguish **perfect hashing**, **minimal perfect hashing**, and ordinary dynamic hash tables.
2. Explain why the "collision-free" property is only guaranteed over a **fixed key set S**.
3. Construct a **two-level FKS** perfect hash table and perform lookups in **O(1) worst-case time in the number of keys** after preprocessing.
4. Explain intuitively why the FKS method can achieve **O(n) space** and **O(n) expected build time** in an appropriate model.
5. Handle **keys outside the set**, duplicate keys in input data, key changes, and trade-offs with other structures.

## 1. Why Does a Static Key Set Create a Special Opportunity?

Suppose a system has a set of instruction codes fixed for a software release:

```text
S = {12, 22, 32, 42}

12 → handle command A
22 → handle command B
32 → handle command C
42 → handle command D
```

The program needs to look up command codes millions of times, yet **never inserts or deletes command codes at runtime**. An ordinary hash table can still be fast on average, but occasionally must step through colliding elements. For a known static set, we can choose a specialized mapping that gives every code in S its own dedicated location.

Some scenarios where key sets are typically static or nearly static:

- Keywords and operator names of a compiler fixed by language version.
- Message codes or opcodes of a protocol.
- Sets of labels, resource IDs, or configuration identifiers fixed when packaging an application.
- Read-heavy indexes over a dataset that only changes between releases.

**Static does not necessarily mean all values are immutable.** You can keep the **key** set fixed while updating associated values if the layout and lookup rules remain unchanged. What perfect hashing requires is that the **supported keys** are not added, deleted, or modified while using the constructed function.

### Distinguishing Three Requirements

| Problem | What Is Known | Common Choice |
| --- | --- | --- |
| Keys change continuously | Keys inserted/deleted at runtime | Dynamic hash table, search tree, dynamic index structure |
| Keys fixed; frequent exact lookups | Key set S known in advance | Perfect hashing or specialized index |
| Keys fixed; need compact mapping into exactly n slots | n keys known and minimal destination slots desired | **Minimal perfect hashing** |

Not every small key set needs perfect hashing. With just a few elements, a direct lookup table, `switch` statement, sorted array, or linear scan can be simpler. Building a specialized structure is only worthwhile when lookup/memory benefits or static table generation outweigh preprocessing costs.

## 2. Exact Definition: Perfect on Set S

Let `U` be the **universe of possible keys**, `S\subseteq U` be a **known set of n distinct keys**, and `m` be the number of slots in the target table. A function:

\[
h:U\rightarrow\{0,1,\ldots,m-1\}
\]

is a **perfect hash function for S** when:

\[
\boxed{\forall x,y\in S,\quad x\ne y\ \Longrightarrow\ h(x)\ne h(y).}
\]

In other words, the restriction `h|_S` is an **injective mapping**: every key in S gets its own address. There is no requirement for h to be collision-free across **all keys in U**.

### Consequences to Remember

- At least **m ≥ n** target slots are required if every key occupies a distinct slot.
- For keys **in S**, knowing h(x) gives the slot reserved exclusively for x.
- For keys **not in S**, h(x) **still returns an index** and can very well collide with the slot of a key in S.
- Perfection is **not a cryptographic property**: it does not protect against key guessing, tampering, data leakage, or collisions on another key set.

### Minimal Perfect Hashing

If `m=n`, a perfect hash function is called a **minimal perfect hash function (MPHF)**. Then the values `h(x)` for `x\in S` use **exactly the n indices** `0..n-1`, with no wasted target slots.

| Concept | Condition on S | Number of Target Slots |
| --- | --- | --- |
| Ordinary hashing | Collisions allowed | May be smaller or larger than n, depending on layout |
| **Perfect hashing** | No collisions among keys in S | `m\ge n` |
| **Minimal perfect hashing** | No collisions and covers every slot from 0 to n − 1 | `m=n` |

**Be careful:** a perfect hash table may use more than n slots to make construction easier and reduce collisions when picking functions. Thus, **perfect does not imply minimal**. The two-level FKS method in this lesson is **perfect hashing**, but its secondary tables typically contain empty slots; it is not automatically an MPHF.

## 3. How Does Perfect Hashing Differ from an Ordinary Hash Table?

In a dynamic hash table, `hash(key)` typically determines an initial bucket or slot; on collision, lookup continues via probing or chaining. Query cost can grow with collision chain length.

With a perfect hash function built for S, each valid key is assigned to **a single unique slot**, without needing to scan multiple elements to resolve collisions within the built key set.

```text
Ordinary hash table:
12 ─┐
22 ─┼──→ bucket 2 ──→ [12] → [22] → [32]
32 ─┘                    must inspect colliding elements

Perfect hashing on S:
12 ──────────→ slot 1
22 ──────────→ slot 6
32 ──────────→ slot 4
             each key in S has its own slot
```

This does not mean **every operation is O(1) with respect to every parameter**. If a key is a string of length L characters, hashing or comparing the key can take O(L). Saying O(1) usually assumes **fixed-length integer/machine-word keys** where hashing, slot inspection, and key comparison cost constant time in the RAM model.

### Trade-off: Preprocessing Time for Lookup Speed

| Property | Ordinary Dynamic Hash Table | Perfect Hashing for Static S |
| --- | --- | --- |
| New keys at runtime | Usually supported | Not guaranteed after insertion; usually requires **rebuilding** |
| Collisions among stored keys | Can occur, must be resolved | **None** on the built key set |
| Lookup cost | Usually O(1) average/expected, worst case can be large | Can be O(1) **worst-case** after preprocessing if properly designed |
| Preparation cost | Usually incremental key insertion | Includes a step searching for valid hash parameters |
| Memory | Depends on load, buckets, pointers, or tombstones | Depends on representation; FKS uses O(n) slots but has empty spaces |
| Updating the value of an existing key | Usually easy | Can be easy if key set and positions remain unchanged |

**Fast lookup is not the only reason to choose:** cache efficiency, key representation, memory footprint, build-time deployment cost, and mutability also matter.

## 4. Hand-Calculated Example: Avoiding Collisions on Four Keys

Revisit `S=\{12,22,32,42\}`, `n=4`. Let us build a simple two-level hash model to see the idea of **separating colliding groups**.

**Level 1:** use four buckets and `h_1(k)=k\bmod 4`:

```text
12 % 4 = 0 ─┐
32 % 4 = 0 ─┴──→ bucket 0: [12, 32]

22 % 4 = 2 ─┐
42 % 4 = 2 ─┴──→ bucket 2: [22, 42]

bucket 1 and bucket 3 are empty.
```

**Level 2:** each bucket with `k_i` keys is allocated a secondary table of `k_i^2` slots. With two buckets having two keys each, each secondary table gets four slots. For hand calculation, pick the secondary function:

\[
g(k)=\left\lfloor\frac{k}{10}\right\rfloor\bmod 4.
\]

In bucket 0, `g(12)=1` and `g(32)=3` — distinct. In bucket 2, `g(22)=2` and `g(42)=0` — also distinct.

```text
Level 1                          Level 2
bucket 0 ──→ [ -- ][ 12 ][ -- ][ 32 ]
bucket 1 ──→ no secondary table
bucket 2 ──→ [ 42 ][ -- ][ 22 ][ -- ]
bucket 3 ──→ no secondary table

Lookup 22:
  h1(22)=2       → bucket 2
  g(22)=2        → slot 2 of secondary table
  slot holds 22  → found
```

In this example, the number of level-2 slots is `4+4=8`, plus four level-1 bucket metadata/index entries. It is **not minimal** because there are empty slots, yet each valid key is retrieved by a fixed sequence of computations.

**Looking up key 52 not in S:** `h_1(52)=0`, `g(52)=1`, and the corresponding slot in bucket 0 holds **12**. If the program merely reads the value at the target slot without checking the key, it could **mistakenly return 12's value for 52**. This is why many perfect hash tables still **store keys or membership verification data** to distinguish out-of-set queries.

Function `g` here was chosen **by hand for a small example**, not as a general hash family guaranteed for arbitrary datasets. The next section introduces a randomized method with clearer mathematical analysis.

## 5. Two-Level FKS Method: Idea and Invariants

**FKS** is the common name for the two-level perfect hashing method of Fredman, Komlós, and Szemerédi. It exploits an important observation: even if a few buckets contain multiple keys, we can allocate **the square of the group size** for each bucket's secondary table; if the hash functions are chosen appropriately, the total number of secondary slots remains **O(n)**.

Suppose S has n **distinct** keys, `n>0`:

1. Choose a level-1 hash function `h_1` from a **universal hash family** to distribute n keys into **n buckets**.
2. Count `k_i` — the number of keys landing in bucket i.
3. If the sum `\sum_i k_i^2` is too large, pick another `h_1` and redistribute.
4. For each non-empty bucket, allocate a secondary table of **`m_i=k_i^2` slots** (a single-element bucket gets one slot; empty buckets need no secondary table).
5. Choose a secondary hash function `h_{2,i}` **specifically for bucket i**. If two keys in that bucket collide in the secondary table, try another secondary function until **no collisions remain in that bucket**.
6. Store the parameters of `h_1`, the parameters `h_{2,i}`, the secondary tables, and the keys/values needed for lookup. Once built, the functions and positions **do not change** during static usage.

Diagram:

```text
                         S = fixed set of n keys
                                  │
                                  ▼
                    h1 : n level-1 buckets
                   /         |          \
            bucket 0      bucket 1      bucket 2 ...
             k0 keys       k1 keys       k2 keys
               │             │             │
               ▼             ▼             ▼
        secondary k0²   secondary k1²  secondary k2²
        own h2,0        own h2,1       own h2,2

Lookup x:
      bucket = h1(x)
      slot   = h2,bucket(x)
      check slot and key → return value or NOT FOUND
```

### Why Allocate k² Slots for a Group of k Keys?

With a hash family satisfying:

\[
\Pr[h(x)=h(y)]\leq \frac{1}{m}
\quad \text{for }x\ne y
\]

when mapping into m positions, the probability that a distinct pair of keys in the bucket collides in a secondary table of `m=k^2` slots is at most `1/k^2`.

The bucket has `\binom{k}{2}` distinct pairs of keys. Therefore, the **expected number of colliding pairs** is less than:

\[
\binom{k}{2}\frac{1}{k^2}
=\frac{k-1}{2k}<\frac12 \qquad (k\ge2).
\]

Since the number of colliding pairs is a non-negative integer, the probability of having **at least one collision** is no greater than that expectation, i.e. **less than 1/2**. Thus, each random draw of a suitable secondary function has probability **greater than 1/2** of being collision-free. After fewer than two trials on average, we find a valid function for that bucket (under the model assumptions).

For `k=1`, a one-slot table trivially has no collisions; for `k=0`, no table is needed. Because the key set is **static**, once valid secondary functions are found, no collision resolution is needed during lookups.

### Preconditions and Post-Build Invariants

| Component | Invariant |
| --- | --- |
| Input set | n **distinct** keys belonging to the defined hash domain |
| Level 1 | Each key x is assigned to **exactly one** bucket `h_1(x)` |
| Bucket i | Contains exactly `k_i` keys; secondary table has `k_i^2` slots if `k_i>0` |
| Level 2 | Keys in the same bucket have **distinct indices** under `h_{2,i}` |
| Lookup data | Each valid key resides at `table[h_1(x)][h_{2,h_1(x)}(x)]` |
| Keys outside S | Result must be verified so another key's value is not returned by mistake |
| During usage phase | Do not arbitrarily insert, delete, or mutate keys without rebuilding |

**Giving each bucket its own secondary function** is a core detail. Forcing every bucket to share a single secondary function can make collision-freedom across all buckets harder to achieve and breaks the direct independent per-group probability argument above.

## 6. Why Is the Total Number of Slots Only O(n)?

Allocating a `k_i^2`-slot table for bucket i might seem wasteful: if all n keys landed in **one bucket**, its secondary table would need n² slots. FKS prevents this by **re-selecting the level-1 function** until the group distribution is sufficiently balanced.

Suppose level 1 has **n buckets**, and for every pair of distinct keys, the probability of sharing a bucket is at most `1/n`. We have:

\[
\sum_{i=0}^{n-1}k_i=n.
\]

Because `k_i^2=k_i+k_i(k_i-1)`:

\[
\sum_i k_i^2
=n+\sum_{\substack{x,y\in S\\x\ne y}}
  \mathbf{1}[h_1(x)=h_1(y)].
\]

Taking expectation:

\[
\begin{aligned}
\mathbb E\left[\sum_i k_i^2\right]
&=n+\sum_{x\ne y}\Pr[h_1(x)=h_1(y)]\\
&\le n+\frac{n(n-1)}{n}\\
&=2n-1<2n.
\end{aligned}
\]

This means the **expected sum of squared bucket sizes is less than 2n**, even though one specific function draw could yield a poor distribution.

### Level-1 Selection with an Explicit Criterion

We accept `h_1` only if:

\[
\boxed{\sum_i k_i^2\le4n.}
\]

By Markov's inequality and the expectation bound below 2n, the probability of failing the 4n threshold is **less than 1/2**. Thus, a level-1 draw has probability **at least 1/2** of being accepted; the expected number of trials is constant.

Once level 1 meets the condition, the total number of secondary table slots is:

\[
\sum_i m_i=\sum_i k_i^2\le4n.
\]

Adding **n level-1 bucket/metadata entries**, the total slots and metadata scale as **O(n)**. The `4n` bound is a common illustrative threshold in FKS analysis; not every implementation has to use that exact number.

### Good and Bad Distribution Examples

Consider `n=6`:

| Non-Empty Bucket Sizes | Sum `\sum k_i^2` | Evaluation Against Threshold `4n=24` |
| --- | ---: | --- |
| 1, 1, 1, 1, 1, 1 | 6 | Very good; one slot per secondary table |
| 3, 2, 1 | 9 + 4 + 1 = 14 | Accepted |
| 4, 2 | 16 + 4 = 20 | Accepted |
| 5, 1 | 25 + 1 = 26 | Rejected, pick another `h_1` |
| 6 | 36 | Rejected, pick another `h_1` |

The key point is not that **every bucket must be small**, but that the **sum of squares** must be bounded. A few larger buckets are acceptable if the rest are small enough.

### Expected Construction Cost

Picking a level-1 function and distributing n keys into buckets takes **O(n)**, plus O(n) to compute the sum of squares. The expected number of level-1 trials is constant, so the total cost of this phase is **O(n) expected**.

Given an accepted level-1 mapping, total secondary table capacity is at most 4n. Each secondary trial in a bucket initializes `k_i^2` slots and attempts to place `k_i` keys; the expected number of trials is constant. Total expected time for level 2 is therefore:

\[
O\left(\sum_i k_i^2\right)=O(n).
\]

Hence, **total expected build time is O(n)** and finished table space is **O(n)**, assuming O(1) key and hash operations, a sufficiently universal hash family, and independent random trials. **Worst-case build time is not bounded by O(n)**, because functions might need to be re-drawn many times; that is why we distinguish *expected preprocessing* from *worst-case lookup*.

## 7. Lookup After Construction: Fixed Indices and Key Verification

Once the FKS table is built, querying key x proceeds as follows:

```text
lookup(x):
    if key set S is empty: return NOT_FOUND

    i = h1(x)
    if bucket i is empty: return NOT_FOUND

    j = h2_i(x)
    candidate = secondary[i][j]

    if candidate is empty slot: return NOT_FOUND
    if candidate.key != x: return NOT_FOUND
    return candidate.value
```

For fixed-length integer/machine-word keys, after preprocessing, a query requires **one level-1 hash, one level-2 hash, and at most one candidate key comparison**. The number of operations does not depend on n, so lookup time is **O(1) worst-case**, even when querying a key outside S (provided membership checking is implemented as above).

### Membership Checking Cannot Be Skipped

The hash function is only collision-free on keys in **S**. If `z\notin S`, it can still:

- Land in an empty bucket: immediately known absent.
- Land in an empty slot of a secondary table: immediately known absent.
- Land in a slot containing key `x\in S`: **must compare `z` with `x`**, otherwise it will return a wrong result.

Therefore, when implementing an **exact lookup dictionary** using perfect hashing, you should store enough key data to confirm or use a verification mechanism **that produces no false positives**. Having only **a target index** without verification information is usually insufficient to answer membership queries accurately for arbitrary keys outside S.

### Key-Type Dependent Costs

If keys are fixed-width machine integers and hashing takes a constant number of operations, the O(1) model in n fits well. If keys are strings of length L, reading and processing the full string to compute the hash can take **O(L)**; comparing keys can also take O(L) when long prefixes match. In that case, a more accurate statement is **O(1) table accesses plus key-processing cost**.

### Updating Values Without Changing the Key Set

A `key → value` table can update the **value** of a known key at its reserved slot without changing hashes or key placement. That still preserves perfection on S. However, if changing a **key**, adding a key, or deleting a key alters the logical key set being served, the contract must be re-evaluated; the simplest and safest option is to **build a new table** for the new key set.

## 8. Python FKS Implementation Example on Static Integer Keys

The code below implements a two-level **static map** in Python. It accepts a `dict` with **distinct integer keys** in `[0, p)`, where `p=2^{61}-1` is a prime number. Each hash function is parameterized by `a\ne0` and `b`:

\[
h_{a,b,m}(x)=((a x+b)\bmod p)\bmod m.
\]

When `a` is drawn uniformly from `1..p-1` and `b` is drawn uniformly from `0..p-1`, two distinct integer keys below p map to two **distinct, uniformly distributed** intermediate values. After taking modulo m (with `m\le p`), the collision probability does not exceed `1/m`. This is a suitable **universal hash family** construction for an illustrative model. The implementation uses `random.Random(seed)` to make examples reproducible, not to provide cryptographic guarantees.

### Implementation

```python
import random


class StaticFKSMap:
    """Two-level perfect hashing for dict with int keys in [0, 2**61-1)."""

    PRIME = (1 << 61) - 1

    def __init__(self, items, seed=2026):
        # A dict has at most one value per key.
        # This demonstration does not handle arbitrary string/object keys.
        if any(type(k) is not int or not (0 <= k < self.PRIME)
               for k in items):
            raise ValueError("Keys must be int in [0, PRIME)")

        self._size = len(items)
        self._outer_ab = (0, 0)
        self._secondary = []  # Each entry: (a, b, list of slots)
        if self._size == 0:
            return

        rng = random.Random(seed)
        n = self._size

        # Level 1: find distribution with sum(k_i^2) <= 4n.
        while True:
            a = rng.randrange(1, self.PRIME)
            b = rng.randrange(self.PRIME)
            groups = [[] for _ in range(n)]

            for key, value in items.items():
                index = self._index(key, a, b, n)
                groups[index].append((key, value))

            total_squares = sum(len(group) ** 2 for group in groups)
            if total_squares <= 4 * n:
                self._outer_ab = (a, b)
                break

        # Level 2: each group gets its own secondary table of k_i^2 slots.
        secondary = []
        for group in groups:
            k = len(group)
            capacity = k * k

            if capacity == 0:
                secondary.append((0, 0, []))
                continue
            if capacity > self.PRIME:
                raise ValueError("Secondary table exceeds demo hash domain")

            while True:
                a = rng.randrange(1, self.PRIME)
                b = rng.randrange(self.PRIME)
                slots = [None] * capacity
                collision = False

                for key, value in group:
                    index = self._index(key, a, b, capacity)
                    if slots[index] is not None:
                        collision = True
                        break
                    slots[index] = (key, value)

                if not collision:
                    secondary.append((a, b, slots))
                    break

        self._secondary = secondary

    @classmethod
    def _index(cls, key, a, b, capacity):
        # Only called when capacity > 0 and key is in [0, PRIME).
        return ((a * key + b) % cls.PRIME) % capacity

    def _find_entry(self, key):
        # None marks "no entry".
        # Every occupied slot is a (key, value) tuple, even if value=None.
        if (self._size == 0 or type(key) is not int
                or not (0 <= key < self.PRIME)):
            return None

        a, b = self._outer_ab
        bucket = self._index(key, a, b, self._size)
        inner_a, inner_b, slots = self._secondary[bucket]
        if not slots:
            return None

        index = self._index(key, inner_a, inner_b, len(slots))
        entry = slots[index]
        if entry is None or entry[0] != key:
            return None
        return entry

    def contains(self, key):
        return self._find_entry(key) is not None

    def get(self, key, default=None):
        entry = self._find_entry(key)
        return default if entry is None else entry[1]

    def __len__(self):
        return self._size

    def storage_summary(self):
        secondary_slots = sum(
            len(slots) for _, _, slots in self._secondary
        )
        return {
            "keys": self._size,
            "first_level_buckets": self._size,
            "second_level_slots": secondary_slots,
        }


data = {
    12: "Command A",
    22: "Command B",
    32: "Command C",
    42: "Command D",
}

table = StaticFKSMap(data)
print(table.get(22))                    # Command B
print(table.get(32))                    # Command C
print(table.contains(52))               # False
print(table.get(52, "NOT FOUND"))       # NOT FOUND
print(len(table))                       # 4
print(table.storage_summary()["keys"]) # 4

# FKS invariant: total secondary slots <= 4n.
stats = table.storage_summary()
assert stats["second_level_slots"] <= 4 * stats["keys"]

# None value can still be valid data.
with_none = StaticFKSMap({7: None, 19: "x"})
assert with_none.contains(7)
assert with_none.get(7, "missing") is None

empty = StaticFKSMap({})
assert not empty.contains(7)
assert empty.get(7, "missing") == "missing"
```

### Reading the Code by Invariants, Not Just Syntax

**Level-1 step:** for n keys, the program tries `(a, b)` coefficient pairs until the n-bucket distribution has a sum of squares not exceeding `4n`. Those buckets are merely **temporary build-time data**; later they are replaced by the chosen secondary tables.

**Level-2 step:** each bucket of k keys creates a secondary table of `k²` slots. If two keys yield the same index, the program discards the temporary table and tries new parameters. Thus the published table has **no collisions among keys in the same bucket**.

**During lookup:** there is no probing loop. The program computes the level-1 bucket, then the level-2 index, and finally checks `entry[0] == key` to reject keys outside S. Checking `entry is None` separates **an empty slot** from **a valid value of None**.

**On build failure:** level-2 storage is constructed using local variables. If allocating `slots` fails, the constructor does not return a partially built table violating invariants. This sample is not a full library handling every system limit, yet it illustrates the principle of **publishing a structure only once construction succeeds**.

### Intentional Limitations of the Example

- Accepts only non-negative `int` keys smaller than PRIME; **do not** arbitrarily hash strings to integers and assume strings remain collision-free. If two distinct strings were mapped to the same integer during preprocessing, FKS on those integers **cannot recover their distinction**.
- Indices and multiplications are supported by Python's arbitrary-precision integers; when porting to C/C++, avoid **overflow** in `a*x+b` and `k*k`, use proper modular arithmetic, and check allocation limits.
- Function selection uses random trials without a retry cap in this educational version. A production system may add a trial limit, fail/retry reporting, or choose another hash family under resource constraints.
- This is a **static table**: there is no `insert` or `delete` after initialization. Keys and selected hash parameters must not be mutated.
- Hashing in this example is for distribution and demonstrating the structure, **not** a cryptographic hash or protection against malicious inputs.

## 9. Minimal Perfect Hashing: Smaller Does Not Mean Simpler

An **MPHF** maps n keys to **n distinct indices** from 0 to n − 1. It does not reserve sparse `k_i²` secondary tables like basic FKS. However, to build a minimal mapping for a specific key set, the algorithm typically must store **extra metadata** to compute indices (such as graph structures, auxiliary labels, displacement tables, or helper access structures).

```text
S = {cat, dog, fox, owl}

One possible MPHF:
cat → 2
dog → 0
fox → 3
owl → 1

Used index set = {0, 1, 2, 3}.
No two keys in S share an index.
```

**An MPHF does not necessarily sort keys.** Index order is an artifact of the build algorithm and may be unrelated to lexicographic order, insertion order, or ascending IDs. If an application needs sorted iteration or range queries, an MPHF alone does not provide that capability.

### Two Easily Confused "Minimal" Concepts

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "An MPHF uses exactly n output values for n keys in S." | **True** | That is the definition of *minimal* in terms of **output address range**. |
| "An MPHF needs no metadata stored." | **False** | The function must be represented by data/algorithm; practical algorithms have varying metadata costs. |
| "An MPHF uses the fewest bits possible under all models." | **False** | *Minimal* does not mean *minimum-space*. |
| "An MPHF returns distinct values for all keys outside S." | **False** | The collision-free guarantee applies only to keys in S. |
| "An MPHF verifies unseen keys by itself." | **False** | You must store keys or another membership mechanism if exact answers are required. |

**True space accounting** includes not only the n-slot value array, but also the function/metadata describing how to compute indices, keys or membership verification data (if needed), build-time temporary buffers, and data management overhead. An MPHF that saves target slots does not automatically save **total memory** on every small problem.

### Using an MPHF to Index a Value Array

If the key set is controlled, you can build:

```text
index = mphf(key)        // in [0, n)
value = values[index]    // array of length n
```

For keys **guaranteed to belong to S** by an earlier validation stage, these two steps are very convenient. However, if clients can send **arbitrary keys**, you must add a check:

```text
index = mphf(key)
if keys[index] != key:
    return NOT_FOUND
return values[index]
```

If you choose to keep only a **short fingerprint** instead of the full key, you can save memory, but must accept or carefully analyze the **risk of false positives**. When **strictly exact** membership is required, never casually replace key comparison with a collision-prone fingerprint.

## 10. Complexity and Trade-offs Among Alternatives

Let n be the number of **distinct** keys in the fixed set S. When stating O(1) in n, we assume keys are bounded-width machine words and a single hash, key comparison, and array slot access take constant time. For strings or complex keys, add key-processing costs.

| Structure | Construction | Key Lookup | Structural Memory | Key Insert/Delete |
| --- | --- | --- | --- | --- |
| **Unsorted array** | O(n) to copy data | O(n) worst-case | O(n) | Appending at end can be fast; finding position to delete is O(n) |
| **Sorted array** | O(n log n) via comparison sort | O(log n) via binary search | O(n) | Insert/delete may shift O(n) elements |
| **Balanced search tree** | O(n log n) inserting keys one by one | O(log n) worst-case | O(n) | O(log n), excluding complex value costs |
| **Ordinary dynamic hash table** | O(n) average/expected under suitable conditions | O(1) average/expected, can be O(n) worst-case | O(n) for properly managed table size | Supports key set changes |
| **Two-level FKS perfect hashing** | **O(n) expected** with universal hash family | **O(1) worst-case** after build | **O(n)** slots and metadata | Usually **rebuild** on key set changes |
| **MPHF for n keys** | Depends on algorithm and memory constraints | Often constant structure accesses for suitable algorithms | n-slot value array **plus metadata and membership check** | Usually requires rebuild on key changes |

**Read the table in context:** "dynamic hash table O(1) average" does not guarantee zero collisions; "FKS O(1) worst-case" **excludes build time**, does not say arbitrary long string keys are read in O(1) bytes, and does not say the table supports arbitrary key updates.

### What Cost Is Actually Eliminated?

With a built FKS table, a key x in S is found via **two deterministic locations**. We avoid traversing:

- A linked list of a bucket containing many keys.
- A linear/quadratic/double-hashing probe sequence whose length depends on conflicts.
- A path down a search tree of height log n.

Still, the structure may have to read bucket metadata, compute hashes at both levels, and check the candidate key. The number of accesses does not grow with n, rather than **costing zero time**.

### FKS Space Seen from the Example

With n keys, level 1 has n bucket entries. The criterion `\sum k_i^2\le4n` ensures total secondary capacity is at most 4n slots. Total **structural slots** therefore do not exceed a constant multiple of n, yet each position may also contain:

- Empty-slot state or key–value pair.
- Level-2 hash function parameters for that bucket.
- Pointer/offset to the secondary table.
- Padding, allocator overhead, and object data.

Hence **O(n)** is an asymptotic growth bound, not a promise that FKS always uses fewer bytes than an ordinary hash table or an MPHF. For very small n, the metadata of multiple secondary tables can be significant.

### Build Once, Query Many Times

Suppose building FKS takes time `B(n)`, each query takes `L_{\mathrm{FKS}}`, and the application executes Q queries. Approximate total cost:

\[
T_{\mathrm{FKS}}(n,Q)=B(n)+Q\,L_{\mathrm{FKS}}.
\]

If Q is small, the cost of finding perfect hash functions may not pay off compared to using a sorted array or ordinary hash table. When Q is very large and the key set is static, investing in the build phase can be worthwhile. Still, in real structures, **hidden constants** and cache performance can flip the outcome across datasets; benchmark on representative workloads.

## 11. Limitations in Real Applications and Selection Process

### 11.1. What Happens When the Key Set Changes?

Suppose S = {12, 22, 32, 42} already has a perfect function. When adding a new key 52, there is no guarantee `h(52)` differs from all four existing slots. Allowing direct insertion into a colliding slot without changing the structure **breaks** perfection for the new set.

Options:

1. **Rebuild** the function/table for `S'=S\cup\{52\}`, suited when updates are rare and can be batched.
2. Use a **small dynamic hash table as an auxiliary layer** for new keys, then periodically merge and rebuild the static table; the overall system is no longer a single perfect hash table.
3. Switch entirely to a dynamic hash table or tree if keys change frequently.

**Key deletion** also needs specification. If you simply mark an entry "inactive" while keeping the key and function, the structure can keep O(1) lookup at the cost of an active-status bit. If you want to remove the key from the verifier or reclaim memory completely, a rebuild may be necessary. Some specialized dynamic perfect hashing algorithms support updates, but lie outside the scope of static FKS covered here.

### 11.2. String Keys and the Encoding Step

In the Python example, the key universe is integers from 0 to p − 1. For string keys, two distinct strings **must remain distinct** after any transformation used to choose the perfect hash function. If you apply a 32-bit hash to millions of strings and treat the integer result as a unique key, two distinct strings can yield the same intermediate integer; no FKS algorithm can separate two inputs already collapsed together.

Remedies include designing a hash family operating **directly on the string domain**, or using a lossless encoding over the known key set accompanied by **original key verification** when exact lookup is required. Account for reading string bytes and storing character metadata.

### 11.3. Duplicate Keys in Input

Mathematically, a set S **never contains two copies of the same key**. If data arrives as a list:

```text
(12, "A")
(22, "B")
(12, "C")
```

before building you must decide:

- **Map:** keep one value for key 12 (e.g., last value) or report a duplicate error.
- **Multimap:** group values under key 12, then build perfect hashing over the **distinct key set** `{12, 22}`; each key's value can be a list.
- **Each record is an object with its own ID:** replace the key with a unique record ID if both occurrences must be distinguished.

Do not claim n = 3 **distinct keys** when the input actually contains only two distinct keys. For static multimaps, perfect hashing typically applies to **group keys**, while each group holds an appropriate value structure.

### 11.4. Reproducibility and Deploying Prebuilt Tables

Because FKS uses random function selection during construction, two runs can pick different parameters and layouts even for an unchanged key set. This **does not affect** lookup results if tables are built properly. If you want to generate lookup data files that are **stable across builds**, you can:

- Use a consistent build seed/tool and define an input key ordering.
- Save **hash parameters, secondary tables, and format version number** alongside the data.
- Verify invariants, checksums, or test vectors after loading.

A fixed seed aids reproducibility, but does not turn an ordinary hash function into a cryptographic one. When changing key encoding, data byte width, hash calculation, or program version, confirm whether old layouts remain compatible.

### 11.5. Keys Outside the Set: Exact or Probabilistic?

An MPHF or FKS **does not guarantee membership detection** from the index alone. There are three main options:

| Verification Method | Correctness | Memory / Cost |
| --- | --- | --- |
| Store **original key** in slot and compare | Exact if comparison is correct | Costs key storage; for strings, scales with length |
| Use an external exact membership structure | Exact per that structure's contract | Adds extra structure and lookup operation |
| Store only a short fingerprint | Can produce **false positives** if fingerprints collide | Less memory, but requires error probability analysis |

Do not conflate "very low error probability" with "never misidentifying a key," especially in protocol configurations, access control checks, or high-integrity data.

### 11.6. When Should You Choose or Avoid It?

| Practical Requirement | Recommendation |
| --- | --- |
| Fixed keys, huge lookup volume, separate build step acceptable | Consider perfect hashing or MPHF; measure both build and lookup |
| Small number of keys, very simple list | Linear scan, sorted array, or `switch` may suffice |
| Key set updated frequently | Dynamic hash table or balanced tree is better suited |
| Need **sorted iteration** or range queries | Sorted array, balanced tree, or ordered index fits better |
| Need compact target slots of size exactly n | Consider MPHF, but count metadata and key checking too |
| Need predictable worst-case lookup time | FKS after preprocessing is a strong choice when static keys hold |
| Cannot afford a build step or build-time peak RAM | Analyze preprocessing cost carefully, or use a simpler structure |

## 12. Verification Procedure for a Perfect Hash Table

**Do not just verify zero colliding pairs and declare the entire API correct.** Also verify lookups of keys outside the set, special keys/values, and metadata consistency.

### Build Phase Checklist

1. **Does the input genuinely have n distinct keys?** If duplicates exist, apply policy before selecting functions.
2. **Does the hash family fit the key domain?** For FKS, you need a sufficiently strong collision probability bound and valid parameter ranges.
3. **Does each bucket hold exactly k_i keys?** The sum of k_i must equal n.
4. **Does level 1 satisfy the sum-of-squares bound?** If using threshold 4n, verify `sum(k_i²) ≤ 4n`.
5. **Are secondary tables sized properly?** For k_i > 0, allocate k_i² slots; for empty buckets, never compute hash modulo 0.
6. **Zero internal collisions remaining?** Confirm each key in a bucket goes to a distinct slot.
7. **Are metadata and slots ready before publishing?** If allocation fails, never expose a half-built table.

### Lookup Phase Checklist

| Test Case | Expected Result |
| --- | --- |
| Every key in S | Returns right value; no two keys share a secondary slot |
| Key not in S, landing in empty bucket | Returns NOT_FOUND |
| Key not in S, landing in empty secondary slot | Returns NOT_FOUND |
| Key not in S, colliding on **slot address** with a key in S | **Compares key and returns NOT_FOUND** |
| Stored value is 0, False, or None | Still treated as a valid value if key exists |
| Empty key set | Returns NOT_FOUND without modulo 0 |
| Single key | Finds that key, rejects all others |
| Minimum/maximum key in defined domain | Hashes and compares accurately without overflow |
| Updating value without changing key | Lookup returns new value without changing hash functions |

### Counting Slots and Integrity

For FKS with threshold `4n`, we can assert:

\[
\begin{aligned}
\sum_i k_i &= n,\\
\sum_i k_i^2 &\le 4n,\\
\#\{\text{slots holding valid keys}\} &= n.
\end{aligned}
\]

And for every key x in S, verify the invariant:

\[
\operatorname{secondary}[h_1(x)]
\bigl[h_{2,h_1(x)}(x)\bigr].key=x.
\]

A stronger test compares many queries against a **reference map**: all valid keys return the right values, while representative sampled out-of-set keys are rejected. This catches implementation bugs; **verifying perfection on S** still requires checking **all n keys** during construction.

## 13. Self-Check Exercises

### Exercise 1 — Checking the Definition

Given `S=\{4,8,12\}` and `h(x)=x\bmod5`, is function h perfect on S? Is it minimal?

**Answer:** `h(4)=4`, `h(8)=3`, `h(12)=2` — three distinct values, so h is **perfect on S**. However, m = 5 while n = 3, so it is **not minimal**.

### Exercise 2 — Tracing Positions in the Two-Level Example

With `S=\{12,22,32,42\}`, level 1 `h_1(x)=x\bmod4`, level 2 `g(x)=\lfloor x/10\rfloor\bmod4`, determine the secondary table and slot holding key 42.

**Answer:** `h_1(42)=2`, `g(42)=4\bmod4=0`. Key 42 sits in **bucket 2, secondary slot 0**. The same bucket holds key 22 at secondary slot 2.

### Exercise 3 — Out-of-Set Key

In Exercise 2's example, key 52 is not in S yet lands in an occupied slot. Why is simply reading the value at the index insufficient?

**Answer:** `h_1(52)=0` and `g(52)=1`, matching the slot holding key 12. Without comparing candidate keys, the system could **wrongly return key 12's value for query 52**.

### Exercise 4 — Computing FKS Slot Count

A set of n = 6 keys is distributed into buckets of sizes 3, 2, 1, with the rest empty. What is the total number of secondary slots? Does it meet the ≤ 4n condition?

**Answer:** `3²+2²+1²=9+4+1=14` slots, less than `4n=24`. This level-1 configuration is accepted under the criterion.

### Exercise 5 — Rejecting a Bad Distribution

Again with n = 6, a level-1 function puts five keys into bucket 0 and one key into bucket 1. Should it be accepted under the 4n threshold?

**Answer:** No. The sum of squares is `5²+1²=26>24`; pick another level-1 function.

### Exercise 6 — Why k² Secondary Slots?

For a bucket with k = 4 keys, how many secondary slots does FKS allocate? How many distinct pairs of keys can potentially collide? What is the bound on expected colliding pairs if each pair collides with probability ≤ 1/m?

**Answer:** Allocate `m=4²=16` slots. There are `\binom{4}{2}=6` pairs; expected colliding pairs is at most `6/16=3/8<1/2`. Thus each secondary function choice succeeds with probability greater than 1/2 under the stated argument.

### Exercise 7 — Distinguishing Time Complexities

To which **phase** does the statement "FKS has O(1) worst-case time" apply? Is it true that the entire build and lookup process takes only O(1) time?

**Answer:** It applies to **each lookup after construction is complete**, assuming machine-word keys and constant-cost hashing/comparison. **Construction** inspects n keys and takes **O(n) expected** time, not O(1); the number of random trials can be large in the worst case.

### Exercise 8 — MPHF and Memory

An MPHF for n = 100 keys returns indices from 0 to 99 with no duplicates in S. Can we conclude the entire structure uses only 100 memory slots and detects every unseen key without comparison?

**Answer:** No. You must store **metadata to evaluate the function**, and you may need original keys or a membership checking structure. Only the index range has size n; total memory and checking out-of-set keys are separate issues.

### Exercise 9 — Changing the Key Set

A system built a perfect hash over 1,000 product codes. Hundreds of codes are added and deleted daily. Should we insert new keys directly into the old perfect table and expect zero collisions?

**Answer:** No. Perfection was guaranteed for the **old key set**. Consider a dynamic hash table, an auxiliary update layer, or periodic rebuilding; the choice depends on update frequency and preprocessing cost.

### Exercise 10 — Map or Multimap?

Keyword `"array"` maps to documents `doc1,doc5,doc9` and `"stack"` maps to `doc2,doc9`. If building a perfect hash on the static keyword set, what should each slot contain?

**Answer hint:** The perfect hash is built on the **two distinct keys** `"array"` and `"stack"`; each slot can hold the corresponding **list/set of documents**. The multiple values of one keyword are not three separate keys for the perfect hash function.

---

**Takeaway:** **Perfect hashing** eliminates collisions **over a static key set S**, without preventing out-of-set keys from mapping onto occupied slots. The **two-level FKS** method uses n level-1 buckets, `k_i²`-slot secondary tables, and randomized hash selection to achieve **O(n) space**, **O(n) expected build time**, and **O(1) worst-case lookup** in the number of keys after preprocessing. **Minimal perfect hashing** uses exactly n target indices yet still incurs metadata and membership-verification costs. Only choose these representations after confirming **the key set is truly static**, along with requirements for out-of-set keys, memory, and query volume.
