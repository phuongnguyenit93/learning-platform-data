# Good Hash Functions, Uniform Distribution, and Assumptions Used in Analysis

> **Chapter:** Hash Tables  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A hash table is often introduced with the claim: "Key-based insertion, lookup, and deletion take `O(1)` average time". Yet that conclusion **does not automatically hold** just because we wrote a `hash(key)` function. We must ask: how are keys distributed across buckets, how many entries are stored, how are collisions resolved, can the input be adversarial, and is `O(1)` **expected**, **amortized**, or **worst-case** time?

A hash function can be very fast yet send every practical key into the same bucket. Conversely, a table with **collisions** does not necessarily have a poor hash function: when the key count is large relative to the bucket count, collisions are natural and even unavoidable.

This lesson explains the right way to think about **good hash functions**, **uniform distribution**, and the **probabilistic assumptions** that underlie hash table performance analysis. These concepts serve the goal of `COMPUTER_SCIENCE_DATA_STRUCTURES`: mastering invariants, operations, and time/memory complexity of arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs to pick the right representation.

## 1. From key to storage location: two steps to distinguish

A hash table stores `(key, value)` pairs of a map or unique keys of a set. A key is transformed into a hash code and then into a **candidate location** in storage.

Suppose the table has `m > 0` buckets numbered `0` through `m-1`. We can model this as:

\[
\text{key}\xrightarrow{\,H\,}\text{hash code}
\xrightarrow{\,g_m\,}\{0,1,\ldots,m-1\}.
\]

The combined notation is often written:

\[
h:K\longrightarrow\{0,1,\ldots,m-1\}.
\]

One way to map an integer hash code to a bucket is `g_m(z) = z mod m`, though not every hash table uses exact modulo; some systems use a bit mask when `m` is a power of two, or feed the hash code into a **probe sequence**.

```text
       key = "HS102"
             │
             ▼
       H(key): hash code
             │
             ▼
       bucket index = g_m(H(key))
             │
             ├── compare with first candidate key
             ├── compare with second candidate key (if collision)
             └── find matching key or conclude absent
```

**A hash function does not prove a key exists.** It only guides the search. A **correct** hash table still checks key equality; distinct keys can share the same hash code or storage position.

### 1.1. A hash code differs from a unique identifier

For example, with `m=5` and `h(k)=k mod 5`:

| Key `k` | `h(k)` | Bucket |
|---:|---:|---:|
| 7 | 2 | 2 |
| 12 | 2 | 2 |
| 17 | 2 | 2 |
| 9 | 4 | 4 |

The three keys `7,12,17` share a bucket yet remain **three distinct keys**. The hash table must have a collision-resolution strategy such as **separate chaining** (each bucket holds multiple entries) or **open addressing** (probing to other slots according to a rule).

If we already have two distinct keys `a≠b` yet `h(a)=h(b)`, we cannot look only at `h(a)` and conclude `a=b`.

### 1.2. Required properties for accurate lookup

For keys considered equal under the map/set contract, we must have:

\[
a=b\quad\Longrightarrow\quad H(a)=H(b).
\]

During a structure's active use, hash calculation and equality checking must be **consistent**. If an attribute of a key affecting hash/equality is mutated after insertion, looking up that key again can fail even though the entry still sits in the table.

Conversely:

\[
H(a)=H(b)\quad\not\!\Longrightarrow\quad a=b.
\]

Collisions do not violate correctness if collision resolution and key comparison are designed properly.

We must also distinguish **correctness** from **performance**: a constant hash function `H(k)=0` for all keys can still work in a chained table **logically correctly**, provided full key comparison is done, yet it typically degrades performance to linear search.

## 2. What does "a good hash function" mean?

In the context of hash tables, a good hash function usually meets these goals:

1. **Consistent with equality:** equal keys produce equal hash codes.
2. **Stable while the key is stored:** the same key, in the same table context, must locate where it was inserted.
3. **Reasonable distribution on practical key sets:** avoid clustering a huge group of keys into just a few buckets.
4. **Suitable computation cost:** hash calculation speed must not be so high that it negates lookup savings.
5. **Appropriate for input risks:** when outsiders can choose keys to force collisions, consider vulnerability to performance-degradation attacks.
6. **Supports table resizing policies:** when `m` changes after a rehash, choosing the new bucket must still use the same rules and valid data.

Traits often mentioned such as the **avalanche effect** (a small change in input flips many output bits) or good mixing of high/low bits are engineering signs of many strong hash mixers. However, they are **not sufficient criteria** to prove good distribution across every key kind; a nice-looking histogram does not prove immunity to collision attacks.

### 2.1. Uniform distribution is relative to the input data

Suppose we use `h(k)=k mod 10`.

- For keys `0,1,2,\ldots,999`, bucket counts are nearly equal.
- For keys `10,20,30,\ldots,990`, **every key** goes into bucket `0`.

```text
Key:        10  20  30  40  50  ...
h(k)=k%10:   0   0   0   0   0  ...

Bucket:
0  → [10,20,30,40,50,...]
1  → []
2  → []
...
9  → []
```

Modulo itself is not always bad. It can work fine when keys have an appropriate distribution and table size is well chosen. The issue is **the interaction between the hash function, bucket compression method, the value of `m`, and the structure of the key set**.

For example, codes generated in fixed strides can cause `mod m` to expose patterns. Tables using `m=2^p` often take a slice of low bits; in that case a mixer is needed to ensure the low bits carry enough information from the whole key rather than relying only on a few fixed bits.

### 2.2. Hash computation cost is also part of algorithm cost

If keys are fixed-width integers, hashing can be treated as an `O(1)` operation in the RAM model. If a key is a string without a pre-stored hash code, reading `L` characters is needed to compute the hash code; cost can be `O(L)`.

When lookup also has to compare keys to distinguish colliding entries, comparing two long strings can take up to `O(L)` in the worst case.

Thus the statement "hash map lookup is expected `O(1)`" should be read **with respect to entry count `n`**, assuming **hashing and key comparison take constant time**, or by stating key-length cost separately.

### 2.3. Hash functions for hash tables need not be cryptographic

Hash functions used in data structures usually prioritize speed and distribution. Cryptographic hash functions have additional goals, such as making it hard to find inputs yielding the same digest under a given threat model.

- **Fast, non-cryptographic hashes:** suitable for trusted data and high throughput needs.
- **Secret-keyed hashes or designs resistant to adversarial inputs:** useful when an attacker can send many unfavorable keys.
- **Cryptographic hashes:** do not automatically guarantee that taking `mod m` for an arbitrary `m` yields an ideal distribution in all settings; how the hash maps to buckets still matters.

In particular, a randomized "universal" hash family **is not automatically** a cryptographic hash secure against an adaptive adversary able to observe or deduce the seed.

## 3. Collisions cannot be eliminated completely

Suppose there are `m` buckets and `n` distinct keys. If `n>m`, by the **Dirichlet (pigeonhole) principle**, at least two keys must fall into the same bucket, regardless of how good the hash function is.

Even when `n≤m`, collisions can still happen. The **practical goal** is not guaranteeing "never collides", but keeping the number of keys inspected per operation small enough, or ensuring the probing strategy works efficiently.

### 3.1. Why do collisions not prove a poor hash?

Suppose `m=1,000` buckets and we insert `n=40` distinct keys. If each key's bucket is chosen **independently and uniformly** over the buckets, the expected number of colliding **key pairs** is:

\[
\mathbb E[\text{colliding pairs}]
=\binom{n}{2}\frac{1}{m}
=\frac{n(n-1)}{2m}.
\]

With `n=40,m=1000`:

\[
\mathbb E[\text{colliding pairs}]=\frac{40\cdot39}{2000}=0.78.
\]

The number `0.78` is the **expected number of colliding pairs**, not the number of buckets with collisions and not a probability. To ask "what is the probability of **at least one** collision?", under independent uniform placement and `n≤m`, we have:

\[
P(\text{no collision})
=\prod_{i=0}^{n-1}\left(1-\frac{i}{m}\right).
\]

When `n` is small relative to `m`, a standard approximation is:

\[
P(\text{at least one collision})
\approx1-\exp\!\left(-\frac{n(n-1)}{2m}\right).
\]

In the example above, the approximation gives a collision probability around `1-e^{-0.78}≈54\%`. This illustrates the "birthday" paradox: **a collision can occur quite readily even with an ideal hash function**. Do not judge hash quality solely by finding one pair of keys in the same bucket.

### 3.2. Hash collisions and bucket collisions

Two levels must be distinguished:

- **Hash collision:** `H(a)=H(b)` in the original hash-code space.
- **Bucket collision:** `g_m(H(a))=g_m(H(b))`, even though original hash codes may differ.

Because bucket count is usually vastly smaller than the hash-code space, bucket collisions typically appear well before raw hash-code collisions.

Example:

```text
H(7)  = 102
H(12) = 202
m = 10

H(7) != H(12)
102 mod 10 = 2
202 mod 10 = 2

→ Two distinct keys, two distinct hash codes, yet both share bucket 2.
```

## 4. Load factor: the quantity governing expected cost

Let:

- `n`: number of key–value pairs currently stored;
- `m`: number of buckets or slots in the table, depending on collision mechanism;
- `α=n/m`: **load factor**.

\[
\alpha=\frac{n}{m}.
\]

For example, with `n=750` entries and `m=1000` buckets, `α=0.75`.

**Distinguish by collision mechanism:**

- With **separate chaining**, a bucket can hold more than one entry; `n` can exceed `m`, so `α>1` remains valid.
- With **open addressing** storing at most one entry per slot, we normally require `n<m` to leave empty slots for search/insertion; `0≤α<1` is the standard analysis range.
- If open addressing uses *tombstones*, performance also depends on the count of uncleaned deleted slots, not just `n/m` of live keys.

### 4.1. Why control load?

If `m` stays fixed while more and more keys are added, the probability of hitting a crowded bucket or lengthening probe chains increases. A good hash **cannot compensate indefinitely** for an overloaded table.

Conversely, increasing the bucket count lowers load at the expense of unused memory. This is a trade-off among time, memory, and **rehash** cost on resize.

A common policy is to expand the table when `α` crosses a library-defined threshold. The exact threshold depends on collision strategy, hardware, key types, and latency targets; there is no single right threshold for everything.

## 5. Simple uniform hashing assumption

In theoretical analysis, a strong and convenient model is **simple uniform hashing** (SUHA): for each distinct key, its bucket location is treated as chosen **uniformly and independently** among the `m` buckets.

We have:

\[
P(h(k)=j)=\frac{1}{m}
\quad\text{for all buckets }j,
\]

and positions of distinct keys are assumed independent under the idealized model.

**This is an analytical assumption**, not something guaranteed for an arbitrary deterministic hash function and arbitrary key set. If a fixed hash function runs on fixed data, bucket positions are already determined—there is no randomness unless we impose a probability model on keys or on choosing the hash function.

### 5.1. "Each key is uniformly distributed" is not enough to conclude keys are independent

Consider picking `J` uniformly at random from `{0,...,m-1}`, and setting:

```text
h(k) = J  for all keys k
```

For **each individual key**, `h(k)` still has a uniform distribution across the `m` buckets. Yet all keys **always** land in the same bucket because they share `J`.

This example proves:

- **Uniform marginal distribution** per key is insufficient.
- We must consider **correlation among different keys**.
- Expected collision count and chain length usually require at least an assumption about **pairwise collision** probability, and sometimes stronger assumptions.

Therefore, the statement "the hash function distributes uniformly" must specify over which data and under which probabilistic model.

### 5.2. Uniformity assumption vs. empirical observations

Seeing a relatively flat histogram across 1,000 buckets on 10,000 test keys is a good sign for **that test set**. Yet this does not prove:

- Every other key set distributes uniformly.
- Keys are independent in placement.
- No adversarial input puts all keys in the same bucket.
- Worst-case time is bounded by a constant.

Probabilistic analysis for expected bounds must name the **source of randomness** and the conditions under which the probability is meaningful.

## 6. Separate chaining: from uniform distribution to expected `O(1+α)`

In **chaining**, the table has `m` buckets. Each bucket keeps a structure holding the keys hashed there, such as a linked list, small dynamic array, or other structure.

```text
Bucket 0 ──▶ []
Bucket 1 ──▶ [(A,10)] ──▶ [(B,20)]
Bucket 2 ──▶ []
Bucket 3 ──▶ [(C,30)]
...
Bucket m-1
```

With `n` keys and a uniform distribution model, the **expected length of a bucket** is:

\[
\mathbb E[\text{bucket length}]=\alpha=\frac{n}{m}.
\]

In particular, when querying an **absent** key under uniform buckets, the cost to consider is `O(1)` to locate the bucket plus `O(\alpha)` expected to scan entries in the bucket:

\[
\mathbb E[T_{\text{lookup miss}}]=O(1+\alpha).
\]

Successful lookup, insertion if absent, and deletion by key also typically have expected cost `O(1+\alpha)` in a suitable chaining model (with assumptions on distribution, bucket entry ordering, equality checks, and key operation costs).

If the table keeps `\alpha≤c` for a constant `c`, it follows that:

\[
O(1+\alpha)=O(1).
\]

This is the exact chain of reasoning behind the claim "a hash table has `O(1)` expected lookup" for chaining.

### 6.1. Why is expected bucket length `n/m`?

For a bucket `j`, define the indicator variable:

\[
X_i=\begin{cases}
1,&\text{if key }k_i\text{ lands in }j,\\
0,&\text{otherwise}.
\end{cases}
\]

The bucket length is `X=\sum_{i=1}^{n}X_i`. If each key satisfies `P(h(k_i)=j)=1/m`, by **linearity of expectation**:

\[
\mathbb E[X]
=\sum_{i=1}^{n}\mathbb E[X_i]
=\sum_{i=1}^{n}\frac1m
=\frac nm=\alpha.
\]

This conclusion specifically about **expected length of a fixed bucket** **does not require** the indicator variables to be independent; only the marginal probabilities are needed. However, deriving query costs for a **conditionally chosen** key or proving collision resistance may need additional assumptions about key pairs and storage strategy.

### 6.2. For an arbitrary query, pairwise collisions matter more than just a histogram

Suppose we look up a key `q` not in `S`. The number of stored keys colliding in bucket with `q` is:

\[
C_q=\sum_{k\in S}\mathbf1[h(k)=h(q)].
\]

If for every key other than `q`, the collision probability satisfies `P(h(k)=h(q))≤1/m`, then:

\[
\mathbb E[C_q]\le\frac{n}{m}=\alpha.
\]

This argument explains why a **universal hash family** can suffice to achieve good expected bounds for unsuccessful lookups in chaining, even without full mutual independence of all keys.

### 6.3. Worst case can still be linear

If all `n` keys fall into the same bucket, a lookup for an absent key in that bucket must compare up to `n` entries if the bucket is a linear list:

\[
T_{\text{worst}}(n)=\Theta(n).
\]

No matter how large `m` is, an unfavorable hash function or adversarial data can produce this effect. Different libraries may use tree-based buckets or other mechanisms to improve the worst case, but you should not infer from the name "hash table" that every implementation shares the same bound.

## 7. Open addressing: a good hash isn't enough, probe sequences must be good too

With **open addressing**, each slot generally holds at most one entry, and when the initial slot is taken, the algorithm tries other slots in the same table.

A **probe sequence** depends on the key and probe attempt number:

\[
h(k,0),h(k,1),h(k,2),\ldots
\]

Common probing schemes:

- **Linear probing:** try `h(k),h(k)+1,h(k)+2,...` modulo `m`.
- **Quadratic probing:** offset is a quadratic function of probe count.
- **Double hashing:** step size depends on a second hash function.

Even when the **first** position is uniformly distributed, how the probe sequence is formed still affects performance. In particular, linear probing exhibits **primary clustering**: contiguous blocks of occupied slots tend to grow, increasing probe counts.

### 7.1. *Uniform hashing* assumption for open addressing

In a strong idealized model, for each key we treat the order of slots in its probe sequence as a **uniform random permutation** of the `m` positions, independent of other keys' sequences.

This is an assumption about the **entire probe sequence**, much stronger than "the first bucket is uniformly distributed". Linear probing with `+1` steps **does not** satisfy this uniform random permutation model.

If `\alpha=n/m<1` and the idealized assumptions hold, the classic expected bounds for probe counts are:

- **Unsuccessful lookup** (or inserting into an empty slot):

\[
\mathbb E[\text{unsuccessful probes}]
\;\le\;\frac{1}{1-\alpha}.
\]

- **Successful lookup**, in standard analysis with keys inserted and distributed under the corresponding model:

\[
\mathbb E[\text{successful probes}]
\;\le\;\frac{1}{\alpha}\ln\frac{1}{1-\alpha},
\quad 0<\alpha<1.
\]

These are **expected bounds under model assumptions**, not worst-case times, and must not be blindly applied verbatim to all linear/quadratic probing or deletion strategies with tombstones.

### 7.2. As load approaches 1, cost rises rapidly

From the ideal unsuccessful upper bound `1/(1-\alpha)`:

| Load factor `α` | Ideal average probe bound for miss |
|---:|---:|
| 0.25 | `1/(1-0.25)≈1.33` |
| 0.50 | `2` |
| 0.75 | `4` |
| 0.90 | `10` |
| 0.95 | `20` |
| 0.99 | `100` |

Even when initial slots are well distributed, **open addressing can become expensive when nearly full**, because finding an empty slot or confirming absence takes many probes.

With linear probing, clustering can alter cost significantly; detailed analysis requires a dedicated model or measuring performance on the specific implementation.

### 7.3. Deletion also affects observed distribution

In an open-addressing table, deleting a key and marking its slot as **never used** can break the probe path for keys placed farther down due to collisions.

A common approach uses a *tombstone* state:

```text
EMPTY      = never used, lookup can stop here
OCCUPIED   = holds a key
DELETED    = key removed, yet probe sequences may pass through
```

A table with `n` live keys and many tombstones can still require probing many slots even when `\alpha=n/m` is low. Consider **effective occupancy** or tombstone cleanup mechanisms in real evaluations.

## 8. Universal hashing: using randomness to reduce key-set dependence

One way to avoid picking **a fixed hash function easily broken by a specific dataset** is to choose a function at random from a **hash family**.

A family `\mathcal H` is called *universal* if for every pair of **distinct** keys `x≠y`:

\[
P_{h\leftarrow\mathcal H}[h(x)=h(y)]\le\frac1m.
\]

Probability is taken over **randomly choosing `h`**, not from assuming keys themselves are naturally "random". This property suffices to bound the **expected collision count** for a fixed query key against a fixed key set in the chaining model.

### 8.1. An example family for integer keys

Choose a prime `p` larger than all non-negative integer keys under consideration, and `1≤m≤p`. Pick uniformly at random:

\[
a\in\{1,\ldots,p-1\},\qquad
b\in\{0,\ldots,p-1\}.
\]

Define:

\[
h_{a,b}(x)=\big((ax+b)\bmod p\big)\bmod m.
\]

For keys in `\{0,\ldots,p-1\}` and uniform choices of `a,b` as above, this is a universal family in the sense of bounding pairwise collision probability for distinct keys.

**Two important limitations:**

1. If keys can be greater than or equal to `p`, there must be an encoding rule into a valid domain **that does not accidentally equate distinct keys**; merely taking `x mod p` could turn distinct keys into the same remainder.
2. Universal hashing **does not mean** every hash sequence has full independence, nor does it mean "unattackable" if an adversary knows parameters and chooses keys adaptively.

### 8.2. Why does randomization help analysis?

For a key set `S` **fixed independently of the random choice of `h`**, the universal property says each pair `x≠y` collides with probability at most `1/m`.

Hence the expected number of collisions involving a query `x` against `n` other keys is at most around `n/m`. If `n/m=O(1)` is maintained, chaining can achieve `O(1)` **in expectation over the choice of hash function** in the appropriate model.

This is the more rigorous meaning of "hash maps have good average speed". The source of randomness can reside in **choosing the hash function randomly when creating the table**, without needing to assume users send random keys.

## 9. Python example: chained hash table with a randomly chosen hash family

The following example implements a **simple hash set** for integer keys in `0..p-1`. It does not use the built-in hash table as its primary storage; each bucket is a Python `list` holding colliding keys.

Choose `p=1009` prime and `m=7` buckets. Parameters `a,b` are chosen once in the constructor. The goal is to illustrate **hash functions**, **collisions**, the **unique-key invariant**, and **chaining** — not to build a production library.

```python
from __future__ import annotations

from random import SystemRandom


class UniversalChainedIntSet:
    def __init__(self, buckets: int = 7, prime: int = 1009) -> None:
        if not 1 <= buckets <= prime:
            raise ValueError("require 1 <= buckets <= prime")
        # Contract: prime is prime; keys lie in [0, prime).
        self._prime = prime
        self._bucket_count = buckets
        rng = SystemRandom()
        self._a = rng.randrange(1, prime)
        self._b = rng.randrange(0, prime)
        self._chains: list[list[int]] = [[] for _ in range(buckets)]
        self._size = 0

    def _bucket_index(self, key: int) -> int:
        if not isinstance(key, int) or not 0 <= key < self._prime:
            raise ValueError("key outside supported domain")
        return ((self._a * key + self._b) % self._prime) % self._bucket_count

    def add(self, key: int) -> bool:
        chain = self._chains[self._bucket_index(key)]
        if key in chain:
            return False  # key already present, do not increment size
        chain.append(key)
        self._size += 1
        return True

    def contains(self, key: int) -> bool:
        chain = self._chains[self._bucket_index(key)]
        return key in chain

    def discard(self, key: int) -> bool:
        chain = self._chains[self._bucket_index(key)]
        if key not in chain:
            return False
        chain.remove(key)
        self._size -= 1
        return True

    def __len__(self) -> int:
        return self._size

    def bucket_lengths(self) -> list[int]:
        return [len(chain) for chain in self._chains]

    def check_invariants(self) -> None:
        assert sum(map(len, self._chains)) == self._size
        keys = [key for chain in self._chains for key in chain]
        assert len(set(keys)) == len(keys)
        for bucket, chain in enumerate(self._chains):
            assert all(self._bucket_index(key) == bucket for key in chain)


s = UniversalChainedIntSet(buckets=7, prime=1009)
for key in (10, 20, 30, 40, 50, 60, 70):
    assert s.add(key)

assert len(s) == 7
assert s.contains(30)
assert not s.contains(31)
assert not s.add(30)       # no duplicate keys

assert s.discard(30)
assert not s.contains(30)
assert not s.discard(30)
assert len(s) == 6

s.check_invariants()
assert sum(s.bucket_lengths()) == len(s)
```

**Reading the example accurately:**

- Bucket positions can **differ across runs** due to randomly selecting `a,b`. Assertions check only correctness, not predicting a fixed histogram.
- For a given key, `_bucket_index` uses a finite number of integer operations. In the RAM model with fixed-width integers and fixed `p`, hash computation cost can be seen as `O(1)`.
- Python `list` operations `key in chain` and `chain.remove(key)` scan the chain; cost is `O(\ell)` where `\ell` is the number of keys in that bucket.
- If `\ell` is large, there is no `O(1)` worst-case bound. When analyzing via universal hashing and bounded `α=n/m`, the **expected cost over the hash choice** can be good.
- The class **does not auto-resize**, so if you keep adding keys, `α` grows. Real libraries usually have rehash/expansion policies while preserving all logical entries.
- `SystemRandom` merely provides an illustrative way to pick parameters; this family **must not be claimed as cryptographically secure** against adversarial inputs.

### 9.1. Observing histograms and colliding pairs

A check can measure the length of each bucket:

```python
def collision_pairs(bucket_lengths: list[int]) -> int:
    return sum(length * (length - 1) // 2
               for length in bucket_lengths)


# Compare against h(k) = k mod 10 on keys that are multiples of 10.
keys = [10 * i for i in range(40)]
weak_lengths = [0] * 10
for key in keys:
    weak_lengths[key % 10] += 1

assert weak_lengths == [40, 0, 0, 0, 0, 0, 0, 0, 0, 0]
assert collision_pairs(weak_lengths) == 40 * 39 // 2
```

The histogram exposes a structured key set on which `k mod 10` behaves badly. Yet a good histogram in **one experiment** proves neither independence across keys nor security of the function.

For empirical evaluation, test many key distributions: sequential, fixed-stride multiples, keys sharing low bits, real data, and high load. Also measure **hash computation cost**, probes/comparisons, resize time, and real memory, not just collision counts.

## 10. Rehashing and amortization: two different classes of expectation

A hash table usually has an **expansion** policy when the load factor exceeds a threshold. For example, if `n` grows until `α>0.75`, the table may increase `m` and recompute buckets for all existing keys.

```text
Old table: m = 4
bucket 0 → [A, D]
bucket 1 → [B]
bucket 2 → [C]
bucket 3 → [...]

Resize m → m' (e.g., 8)
Rehash each key for the new table:
bucket h_new(A), h_new(B), h_new(C), h_new(D), ...
```

**Rehashing must not change the logical key–value set**, though physical positions, buckets, and certain iterators/handles can change under the container's contract.

A single rehash can take `Θ(n)` because `n` entries must be visited and redistributed. If `m` grows by a multiplicative factor greater than 1 and operations between rehashes have constant expected cost, total reallocation cost spread across many insertions can yield a good **amortized cost**.

Distinguish clearly:

- **Expectation from hashing:** average over randomness in keys or hash functions, under suitable distribution assumptions.
- **Amortization from resizing:** spreading the cost of expensive rehashes over a sequence of operations, without needing every single insert to be cheap.
- **Worst case of a single operation:** one insertion can trigger a `Θ(n)` rehash; a heavily colliding key set can make lookup linear.
- **Worst case of a sequence of operations:** also depends on resize policy, deletions/tombstones, key distribution, and collision strategy.

Saying "insert is `O(1)`" without distinguishing **expected**, **amortized**, and **worst-case** easily leads to faulty conclusions when designing systems requiring predictable maximum latency.

## 11. Adversarial inputs and *hash flooding* risk

In a service accepting keys from external users, an attacker can try crafting many strings or keys that hash to the same bucket. If a bucket uses a linear list, processing `n` keys in one bucket can cost:

```text
Duplicate-checking inserts:
key 1: compare against 0 existing entries
key 2: compare against 1 entry
...
key n: compare against n-1 entries

Total comparisons ≈ n(n-1)/2 = Θ(n²)
```

This is **hash-flooding denial of service** when data is untrusted and the hash/table is predictable. Design mitigations can include:

- Using a **secret-keyed** hashing algorithm suitable for untrusted inputs.
- Limiting key counts/sizes per request and enforcing resource quotas.
- Using buckets with a defense against extreme collision cases if supported by the environment.
- Monitoring chain lengths, probe counts, and abnormal latencies.
- Assessing the adversary model: data fixed before picking the hash differs from an adversary adapting after observing responses.

**No deterministic hash function from a huge key space into `m` finite buckets can guarantee zero collisions.** A hard latency guarantee requires analyzing both the storage mechanism and the adversary model, or considering a structure with worst-case bounds in `n` like a balanced search tree.

### 11.1. Program hashes are not necessarily stable across runs

Some environments use random seeds for hashing certain key types to resist adversarial data. Therefore, do not assume a runtime's `hash(...)` value is suitable to:

- Store as a durable ID in a database.
- Assign data partitions where every process must compute the same value across runs.
- Transmit between different languages expecting the same hash code.

If you need a **stable, versioned, cross-system-compatible** hash, specify the key encoding format and hash algorithm under a dedicated contract, separate from the map's internal hash function.

## 12. Hash table invariants and bugs that render good distribution useless

Even if a hash function is high quality, a hash table can still be wrong if storage invariants fail.

| Invariant / rule | What happens if violated? |
|---|---|
| Equal keys must have compatible hashes | Can insert logical duplicates or fail to retrieve a key |
| Each logical key has exactly one entry in a map/set | Wrong `size`, update/erase hits wrong entry |
| Each entry resides in the bucket/probe chain dictated by current table state | Lookup reports missing even though entry is stored |
| Resize must reprocess all keys when bucket rules change | Entries in old buckets become unreachable under new `m` |
| `0≤size≤capacity` under one-entry-per-slot open addressing | Overwrites or missed slots |
| In chaining, `size` equals sum of entries across all buckets | Wrong length reported and broken resize policy |
| In open addressing, distinguish EMPTY/OCCUPIED/DELETED | Probing stops early after deletion, losing reachable keys |
| Do not mutate hash/equality-affecting fields of stored keys | Hash position no longer matches key after mutation |
| Check equality after hashing | Can mistake two colliding keys for one |

Typical bug: after growing `m` from 8 to 16, the author expands the slot array yet **does not redistribute entries**. A key that previously had `h(k) mod 8 = 3` might now have `h(k) mod 16 = 11`. Without rehashing, lookups under the new rule check bucket 11 while the key sits in bucket 3.

Point to remember: **good distribution helps performance; it does not replace correctness invariants**.

## 13. Choosing a hash table or another structure?

| Need / data | Structure to consider | Reason |
|---|---|---|
| Exact key lookup, trusted data, reasonably spread keys | **Hash map / hash set** | Good expected time, convenient updates |
| Need ascending keys, range queries, predecessor/successor | **Balanced search tree** | Supports ordering, worst-case cost typically `O(log n)` |
| Keys are contiguous integer IDs in a very small domain | **Direct array / bitset** | Direct access, avoids hashing and collisions |
| Nearly static data, fast iteration and binary search | **Sorted key array** | Good locality; search `O(log n)`, yet mid-array updates cost `O(n)` |
| Need chronological FIFO/LIFO | **Queue / stack** | Operation order, not key lookup |
| Need highest-priority entry | **Heap** | Optimizes priority extraction; lookup/deletion by key may need an auxiliary index |
| Manage links between graph vertices | **Adjacency list / matrix**, optionally using hash set for neighbors | Edge representation depends on density, lookup, and traversal |
| Manipulate node handles, frequent insert/delete | **Linked list**, often paired with hash map to find handles | `O(1)` link edits once node is located |

### 13.1. Design example: visited vertex set in DFS/BFS

If a graph has vertices numbered `0..V-1`, a boolean array or bitset as `visited` is often handier than a hash set: vertex IDs index directly without hashing.

If vertex IDs are sparse or distributed strings, a hash set stores visited vertices proportional to actual count instead of allocating an array for an enormous key space.

In either case, **graph traversal cost** still depends on the vertices and edges actually explored. You cannot swap `visited` to a hash table and claim all of BFS is `O(1)`.

### 13.2. Design example: LRU cache

An LRU cache often uses a **hash map** mapping keys to nodes of a **doubly linked list**:

- The hash map finds the node by key in expected `O(1)` when hashing assumptions hold.
- Once the node is located, the doubly linked list moves/deletes the node in `O(1)`.
- If a batch of adversarial keys triggers collisions, **node lookup** time can degrade even while relinking remains `O(1)`.

This example shows complete analysis must add **the combined costs of paired structures** and each structure's conditions, rather than eyeing a single operation in isolation.

## 14. Experimentally evaluating a hash function: what to check?

A sound experiment can measure:

1. **Per-bucket key count histogram:** are any buckets abnormally crowded?
2. **Colliding pair count:** `\sum_j c_j(c_j-1)/2`, where `c_j` is bucket length.
3. **Hit/miss lookup cost:** key comparisons or probe counts.
4. **Actual load factor:** `α=n/m` and effective occupancy if tombstones exist.
5. **Hash computation cost:** especially when keys are long strings.
6. **Rehash time and frequency:** measure latency spikes during expansion.
7. **Memory:** empty buckets, reserved slots, links/nodes, or metadata.
8. **Data diversity:** sequential, strided, shared prefix/suffix keys, real datasets, and potentially adversarial inputs.

Do not measure only average time on one small dataset, because one key set might accidentally "get along" with a weak hash function. To test design risk, actively construct key patterns representing data structure and cross-check against analytical assumptions.

When reporting results, state **table configuration, hash function, size `m`, key count `n`, key distribution, and collision strategy**. Without those parameters, a "30% better hash" chart may not be reproducible or generalizable.

## 15. Misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| "Only zero collisions makes a good hash function." | With `n>m`, collisions are guaranteed; even with `n≤m` they can occur in ideal models. |
| "Two equal hash codes mean two equal keys." | No; key equality must be checked. |
| "The function `h(k)=k mod m` always distributes uniformly." | Depends on key set and `m`; keys in one congruence class pile into one bucket. |
| "A flat histogram on one sample proves `O(1)` expected." | Clear probabilistic assumptions about correlation, keys, and collision handling are needed. |
| "Each key just needs to land uniformly across buckets independently." | Must clarify *independence across keys*; uniform marginals alone do not suffice. |
| "When chaining is full, you cannot insert." | With chaining, a bucket can hold many entries; `α>1` stays valid. |
| "Open addressing can hold `α>1`." | If each slot holds at most one entry, you cannot store more than `m` entries in `m` slots. |
| "Closer to load 1 is better, since it saves memory." | Nearly full open addressing usually probes much longer; there is a substantial trade-off. |
| "Linear probing obeys the full uniform random permutation model." | No; fixed `+1` steps create clustering and require different analysis. |
| "All hash tables have `O(1)` worst case." | Linear chaining and many probing forms can take `O(n)`; resizing can take `O(n)`. |
| "One insert is always `O(1)` if average is `O(1)`." | Rehashes and collisions can make an individual insertion expensive. |
| "Universal hashing means cryptographically secure." | Universality is a pairwise collision probability bound over a family; it does not automatically resist adaptive adversaries. |
| "The more complex the hash function, the better." | Must balance distribution quality, hash cost, input model, and risks. |
| "Runtime hashes are always identical across runs." | Some runtimes randomize hashes; do not use as durable IDs without a stability contract. |
| "Using a good hash skips key comparison on lookup." | Must still verify equivalent keys and handle collisions accurately. |

## 16. Practice exercises and hints

**Exercise 1 — Forced collision.** A table has `m=20` buckets and holds `n=21` distinct keys. Can a hash function put every key in its own bucket? Why?

*Hint:* No. By the pigeonhole principle, at least two keys must share a bucket.

**Exercise 2 — Structured key set.** Use `h(k)=k mod 8` for keys `8,16,24,32,40`. Compute each key's bucket. Why can modulo still work fine on a different key set?

*Hint:* All five go to bucket 0; outcomes depend on key distribution, not just modulo.

**Exercise 3 — Different loads.** A chaining table has `n=300,m=100` and an open-addressing table has `n=75,m=100`. Compute `α`. Are both states valid?

*Hint:* Chaining `α=3` is valid. Open addressing `α=0.75` is valid since empty slots remain.

**Exercise 4 — Expected bucket length.** If `n=1000` keys are uniformly spread across `m=250` buckets, what is the expected length of a bucket? Why does this not mean every bucket has exactly that length?

*Hint:* `α=4`; expectation is a probabilistic average, while actual lengths fluctuate.

**Exercise 5 — Marginal uniformity is not enough.** Pick a number `J` uniformly at random in `0..9` and assign `h(k)=J` for **every** key. For each key individually, is the bucket distribution uniform? Do two distinct keys collide?

*Hint:* Each key has a uniform marginal distribution, yet every pair always collides because they share `J`.

**Exercise 6 — Expected colliding pairs.** With `n=50` keys having independent uniform buckets over `m=1000`, compute the expected number of colliding pairs. Is this result the probability of having at least one collision?

*Hint:* `50·49/(2·1000)=1.225` expected pairs. No: pair count can exceed 1, whereas probability lies in `[0,1]`.

**Exercise 7 — Chaining lookup.** A hash set using chaining has `n` keys and `m` buckets, with hash drawn from a universal family. If `α=n/m≤0.8`, explain why an absent-key lookup can have expected `O(1)` cost assuming constant-cost key operations.

*Hint:* Expected keys colliding with a fixed query is at most `n/m≤0.8`, so total work to find the bucket and compare has a constant bound in `n`.

**Exercise 8 — Nearly full open addressing.** In the idealized uniform probing model, the expected bound for an unsuccessful lookup is `1/(1-\alpha)`. Compute for `α=0.5`, `0.9`, and `0.99`. Lesson learned?

*Hint:* `2, 10, 100` respectively; control load rather than waiting until the table is nearly full to expand.

**Exercise 9 — Deletion in open addressing.** Explain why replacing a newly deleted slot with `EMPTY` can make another key unreachable, even though it still sits farther along the probe sequence.

*Hint:* Lookup may stop upon seeing `EMPTY` assuming no key was placed beyond it; `DELETED` or a properly formulated shifting algorithm avoids the bug.

**Exercise 10 — Rehashing.** A table has `m=8` buckets, then expands to `m=16`. Why can we not leave entries in their old buckets and just update variable `m`?

*Hint:* The bucket-mapping rule changes; `H(k) mod 8` can differ from `H(k) mod 16`. Entries must be redistributed.

**Exercise 11 — String keys.** Why can the claim "hash map lookup is `O(1)`" omit key information when keys are millions of characters long?

*Hint:* Uncached hashing and equality checks can read many characters; cost in key length must be added.

**Exercise 12 — Collision attack.** A public service receives many user-supplied keys. Why can using a predictable hash cause huge latency even if lookups are fast on normal data?

*Hint:* Users can craft keys targeting the same bucket, lengthening chains or probe sequences; evaluate the adversary model and suitable defenses.

**Exercise 13 — Choosing structures.** An application repeatedly queries keys in range `[L,R]` in ascending order and demands a clear worst-case time bound. Why can a balanced search tree make more sense than a standard hash table?

*Hint:* A tree maintains order, supports finding boundaries, and handles range traversal; key operations typically have an `O(log n)` worst-case bound when balanced.

**Exercise 14 — Picking a hash on real data.** An application has integer IDs increasing in steps of 256 and a table with `m=256` buckets. What phenomenon would you check for if using `h(k)=k mod 256`? What experiments are needed before changing functions?

*Hint:* All IDs share remainder 0; inspect histograms/chain lengths, comparison counts, load, and benchmark on both real data and structured input patterns.

---

**Key takeaway:** A **correct** hash function must be consistent with key equality; a **performant** hash function must distribute well for actual keys and the collision strategy used. Collisions themselves do not prove a poor hash. The `O(1)` expected bound of a hash table rests on **specific distribution/probabilistic assumptions**, reasonable key-processing costs, and controlled load factor; a single rehash can cost `O(n)`, while heavy collisions can yield a linear worst case. Clearly separate **uniform, independent, universal hashing, expected, amortized, and worst-case** before deciding between a hash table and another structure.
