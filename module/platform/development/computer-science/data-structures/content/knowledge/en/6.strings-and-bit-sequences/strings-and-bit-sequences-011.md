# Bitset Trade-Offs Across Dense and Sparse Value Domains

> **Chapter:** Strings and Bit Sequences  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Suppose we need to store a set of integer codes and answer: "Has code `x` appeared yet?". A very compact representation is a **bitset** (*bitmap*, *bit vector*): dedicate exactly **one bit to every value that could possibly appear**, setting the bit to `1` if the value is in the set and `0` otherwise.

This saves memory and accelerates bulk set operations when the code domain is small or sufficiently **dense**. However, if only a handful of codes lie scattered across an enormous integer range, a naive bitset wastes massive memory. Choosing properly among bitsets, hash sets, sorted arrays, and compressed bitmaps requires evaluating **universe size**, **element density**, **operation mix**, and **domain-expansion cost**.

This lesson connects bit representations to the broader topics of `COMPUTER_SCIENCE_DATA_STRUCTURES`: invariants and operations across arrays, stacks, queues, hash tables, trees, heaps, and graphs, aiming to choose data structures based on realistic time and memory complexity.

## 1. Bitsets Represent Sets via a Bit Mapping

Suppose the allowed values form a contiguous integer domain:

```text
D = {L, L+1, ..., H}
U = H - L + 1  (number of possible values)
```

We map each value `x` in `D` to a unique bit position:

```text
offset(x) = x - L
bit[offset(x)] = 1  ⇔  x is in set S
bit[offset(x)] = 0  ⇔  x is not in set S
```

For example, domain `D = {0,1,2,3,4,5,6,7}` and set `S = {1,3,6}`:

```text
Value x:       0   1   2   3   4   5   6   7
Bit S[x]:      0   1   0   1   0   0   1   0

                  ↑       ↑           ↑
                x = 1   x = 3       x = 6
```

Only **8 bits**, i.e., one byte, are needed to represent presence/absence for all eight values. This models a **set**: adding the same code twice does not store two copies. If an application needs **how many times** a code appears, a counting structure (such as an array of counters or a hash map) is needed.

Plain bitsets also do not store per-code associated data such as customer names or weights; whenever each key maps to an arbitrary value, an indexed array or hash map may be required.

### 1.1. Distinguishing Universe Size, Element Count, and Density

Three quantities determine costs:

- `U = |D|`: **universe size** (number of possible values).
- `n = |S|`: **number of distinct values actually present**, with `0 ≤ n ≤ U`.
- `p = n / U`: **occupancy density** of the set within the universe, when `U > 0`.

Examples:

| Case | Allowed domain `D` | `U` | Current set `S` | `n` | `p` |
|---|---|---:|---|---:|---:|
| Fairly dense | `0..7` | 8 | `{0,1,3,4,5,6}` | 6 | 75% |
| Sparse in small domain | `0..7` | 8 | `{1,6}` | 2 | 25% |
| Very sparse in large domain | `0..999999` | 1,000,000 | Only 1,000 values | 1,000 | 0.1% |

"**Dense domain**" sometimes refers to integer keys spanning a **small, contiguous** range suited to direct indexing. "**Dense set**" describes a high `n/U` ratio. These two ideas are related yet distinct: a set with very few elements can still justify a bitset if `U` is tiny; conversely, a set with 100,000 elements can remain very sparse if `U` reaches billions.

To avoid ambiguity, this lesson always cites both `U` and `n` when comparing.

### 1.2. Negative Domains and Non-Zero-Based Domains

Domains need not start at 0. With `D = {-2,-1,0,1,2,3,4,5}`:

```text
Value:        -2  -1   0   1   2   3   4   5
Offset x-L:    0   1   2   3   4   5   6   7
Bit:           1   0   1   0   0   0   0   1

S = {-2, 0, 5}
```

The formula `x-L` shifts negative codes to non-negative indices. Before reading/writing a bit, check `L ≤ x ≤ H`. If keys simply span wide positive and negative ranges far apart, `max-min+1` can render a plain bitset impractical.

## 2. Bitset Memory Depends on Universe Size, Not Element Count

An uncompressed bitset requires `U` useful bits; stored in bytes, that is:

\[
B_{\text{bitset}}=\left\lceil\frac{U}{8}\right\rceil\text{ bytes}.
\]

With an array of `W`-bit machine words, it needs `\lceil U/W\rceil` words. Trailing bits in the final word/byte may be **padding bits** and must be ignored during reads or complements.

| `U`: values in domain | Useful bit capacity | Minimum packed byte memory |
|---:|---:|---:|
| 64 | 64 bits | 8 bytes |
| 1,000 | 1,000 bits | 125 bytes |
| 1,000,000 | 1,000,000 bits | 125,000 bytes ≈ 122.1 KiB |
| 100,000,000 | 100,000,000 bits | 12,500,000 bytes ≈ 11.9 MiB |
| 1,000,000,000 | 1,000,000,000 bits | 125,000,000 bytes ≈ 119.2 MiB |

These are costs for the **bit storage alone**, excluding object metadata, allocator overhead, or auxiliary program memory. Its major advantage is **each possible value consumes only one bit**, needing no per-element object or node for present items.

Yet that trait is simultaneously the raw bitset's weakness: even when empty, allocating a fixed universe `U` still consumes all those bits. For `U = 1,000,000,000` with only `n = 100` active codes, a bitset still requires ~**119 MiB** just for bit payload.

### 2.1. Comparison with Hash Sets and Sorted Arrays

Suppose we have `n` distinct integer keys:

| Representation | General memory | Scales with |
|---|---|---|
| Uncompressed bitset | `Θ(U)` **bits** | Size of allowed universe |
| Hash set | `Θ(n)` entries, constant factor container-dependent | Actual keys present; buckets, metadata, load factor slack |
| Sorted array of `n` keys | `Θ(n)` elements | Actual keys present and key width |
| Linked list of keys | `Θ(n)` nodes | Key count and per-node link overhead |
| Adaptive compressed bitmap | Depends on key distribution and compression format | Element count, contiguous runs, bit-group structure |

Hash sets and sorted arrays **do not allocate slots for absent values** across a wide domain. Hence they usually win when codes are huge and scattered.

A bitset also acts as a **direct marker array** when keys are small integer IDs. For string keys, UUIDs, or huge integers, you first need a mapping to compact IDs; if a hash map is needed for that mapping, include the hash map's cost in the total solution.

### 2.2. Computing the Memory Break-Even Threshold

As a rough estimate, suppose a sparse representation uses an average of `h` bytes per **present key** (including overhead):

```text
Bitset:        roughly U / 8 bytes
Sparse store:  roughly h × n bytes

Bitset is smaller when:
    U / 8 < h × n
⇔   n / U > 1 / (8h)
⇔   p > 1 / (8h)
```

**Illustrative** example if `h = 32 bytes/key`:

```text
Theoretical threshold:
p > 1 / (8 × 32) = 1 / 256 ≈ 0.39%
```

With `U = 1,000,000`, the bitset takes ~`125,000 bytes`. With `n = 1,000` keys and an assumed sparse store of `32,000 bytes`, sparse storage is smaller; with `n = 50,000` keys, sparse storage estimates to `1,600,000 bytes`, far exceeding the bitset.

**Never treat 0.39% as a universal constant across systems.** Here `h` is an illustrative assumption, not the exact footprint of Python `set`, C++ `unordered_set`, or any specific container. Overhead, load factor, key type, allocator, compressed bitmaps, and speed requirements can all shift the crossover point.

## 3. Basic Bitset Operations

Given key `x` with offset `i = x-L`, byte index and in-byte bit index are:

```text
byte_index = i // 8
bit_index  = i % 8
mask       = 1 << bit_index
```

Operations:

```text
contains(x): (data[byte_index] & mask) != 0
add(x):      data[byte_index] |= mask
remove(x):   data[byte_index] &= ~mask
toggle(x):   data[byte_index] ^= mask   (flips bit state)
```

In the RAM model with domain and memory preallocated, **checking, adding, or removing an in-domain value** executes a fixed number of arithmetic/bit ops and touches one byte/machine word, taking `O(1)` time.

- `add(x)` is **idempotent**: adding `x` multiple times leaves a single `1` bit.
- `remove(x)` can be defined as removing if present and no-op if absent.
- `toggle(x)` **differs** from adding: if the bit is already 1, toggling turns it into 0.
- Shifts and masks must use wide-enough integer types, avoiding shifting past word width per language rules.

Document behavior for **out-of-domain** `x`. An API might raise an error on adding out-of-domain keys while returning `False` on membership queries. That is a contract choice; never compute an offset and touch memory before bounds checking.

### 3.1. Python Example: Bitset Backed by `bytearray`

The code below uses `bytearray` to show **eight bits per byte**, supporting negative domains. Bit payload always allocates `ceil(U/8)` bytes. Compatible with Python 3.10+.

```python
class BitSetRange:
    def __init__(self, low: int, high: int) -> None:
        if low > high:
            raise ValueError("empty domain is not supported here")
        self.low = low
        self.high = high
        self._width = high - low + 1
        self._data = bytearray((self._width + 7) // 8)
        self._count = 0

    def _locate(self, value: int) -> tuple[int, int]:
        if not self.low <= value <= self.high:
            raise ValueError("value outside the domain")
        return divmod(value - self.low, 8)

    def add(self, value: int) -> bool:
        byte_index, bit_index = self._locate(value)
        mask = 1 << bit_index
        if self._data[byte_index] & mask:
            return False  # already present
        self._data[byte_index] |= mask
        self._count += 1
        return True

    def contains(self, value: int) -> bool:
        if not self.low <= value <= self.high:
            return False
        byte_index, bit_index = self._locate(value)
        return bool(self._data[byte_index] & (1 << bit_index))

    def discard(self, value: int) -> bool:
        if not self.contains(value):
            return False
        byte_index, bit_index = self._locate(value)
        self._data[byte_index] &= ~(1 << bit_index) & 0xFF
        self._count -= 1
        return True

    def intersection(self, other: "BitSetRange") -> "BitSetRange":
        if (self.low, self.high) != (other.low, other.high):
            raise ValueError("bitsets must have the same domain")
        result = BitSetRange(self.low, self.high)
        result._data = bytearray(
            left & right
            for left, right in zip(self._data, other._data)
        )
        result._count = sum(byte.bit_count() for byte in result._data)
        return result

    def __len__(self) -> int:
        return self._count

    def __iter__(self):
        for byte_index, word in enumerate(self._data):
            while word:
                lowest_bit = word & -word
                bit_index = lowest_bit.bit_length() - 1
                offset = byte_index * 8 + bit_index
                if offset < self._width:
                    yield self.low + offset
                word ^= lowest_bit


s = BitSetRange(-2, 5)
assert s.add(-2)
assert s.add(0)
assert s.add(5)
assert not s.add(0)       # does not duplicate element
assert len(s) == 3
assert s.contains(-2)
assert not s.contains(3)
assert not s.contains(100)  # out-of-domain returns False
assert list(s) == [-2, 0, 5]

t = BitSetRange(-2, 5)
t.add(0)
t.add(2)
common = s.intersection(t)
assert list(common) == [0]

assert s.discard(-2)
assert not s.discard(-2)
assert list(s) == [0, 5]
```

In this illustrative class:

- `_count` tracks `1` bits, not `_width`. Invariant: `0 ≤ _count ≤ _width` and `_count` equals the number of `1` bits in the domain.
- `_data` has `ceil(_width/8)` bytes; padding bits in the last byte stay 0 because only in-domain values can be added.
- `add`, `contains`, and `discard` access one byte: `O(1)` in universe size under an array-access model.
- `intersection` scans every byte: `O(ceil(U/8))` in this Python code. Optimized `W`-bit-word implementations process `W` values per operation.
- `__iter__` must scan every byte, including all-zero bytes, before emitting set bits: `O(ceil(U/8) + n)` in this code model.

Maintaining `_count` enables `O(1)` element count queries at the cost of updating it accurately on every mutation. Omitting `_count` and summing `1` bits on demand shifts counting cost to the number of bytes or words.

**Execution note:** if asked for a domain spanning billions of values, do not allocate a massive `bytearray` blindly just to test an example; estimate required memory first.

## 4. Set Operations: Where Bitsets Often Excel

Bitsets perform set operations via logic operations over corresponding bit words. Assume `A` and `B` share **the same domain** and offset convention.

| Set operation | Bit operation | Meaning |
|---|---|---|
| Union `A ∪ B` | `bitsA OR bitsB` | Present in at least one set |
| Intersection `A ∩ B` | `bitsA AND bitsB` | Present in both sets |
| Difference `A \\ B` | `bitsA AND NOT bitsB` | In A but not in B |
| Symmetric difference `A △ B` | `bitsA XOR bitsB` | In exactly one set |
| Complement `D \\ A` | `NOT bitsA`, **masked to U valid bits** | Values in domain not in A |

Example:

```text
D = {0,1,2,3,4,5,6,7}
A = {0,2,5}       00100101   (bit 7 on the left)
B = {1,2,5,7}     10100110

A OR B            10100111   = {0,1,2,5,7}
A AND B           00100100   = {2,5}
A XOR B           10000011   = {0,1,7}
```

When storing `U` bits in `W`-bit machine words, union/intersection over the whole domain takes roughly `ceil(U/W)` word operations:

\[
T_{\mathrm{union}}(U)=\Theta\!\left(\left\lceil\frac{U}{W}\right\rceil\right).
\]

With hash sets, union/intersection iterates present elements and performs lookups/insertions, costing roughly proportional to `n_A` and `n_B` on average under good hashing assumptions. Hence:

- **Small domain or dense sets with frequent intersections/unions:** bitsets are often highly efficient.
- **Huge domain with only a few elements per set:** a raw bitset still scans `U/W` words, whereas iterating sparse sets can be much cheaper.

Important reminder: when `U` is not divisible by `W` or 8, `NOT` also flips **out-of-domain padding bits**. Always mask them back to 0 before treating the result as a valid set.

### 4.1. Counting, Enumerating, and Finding the Next Element

Many CPUs support **population count** (*popcount*) to count `1` bits in a machine word. Across `m = ceil(U/W)` words, counting elements sums word popcounts in `O(m)`. Keeping an accurate counter updated on add/remove returns `n` in `O(1)`, trading an extra field and update logic.

To **enumerate all present values**, a simple bitset must scan empty regions too. On a raw bitmap, scanning words and extracting set bits takes `O(U/W + n)`. In a hash set or array storing `n` keys directly, enumerating all keys is typically `O(n)`.

Bitsets **do not automatically** support `rank(x)` (count `1` bits up to position `x`) or `select(k)` (find position of `k`-th `1` bit) in `O(1)`; succinct/indexed bit structures support those efficiently at the cost of extra index memory and build overhead.

## 5. When the Domain Is Dense: Where Bitsets Win

### 5.1. Small, Contiguous, Frequently Queried Integer Keys

A system tracks classroom IDs 0 through 4095 to mark rooms in use. Domain `U = 4096` needs just:

```text
4096 / 8 = 512 bytes
```

Even if only part of the rooms are active, 512 bytes is a negligible cost for fast membership tests and updates. With multiple room sets (available, under maintenance, booked) needing frequent intersections/unions, bitwise operations provide a clear advantage.

### 5.2. Sieve of Eratosthenes

The Sieve of Eratosthenes marks integers in `0..N` as potentially prime or composite. Using a bitset reduces storage to roughly one bit per number instead of a byte or boolean object, depending on implementation.

However, **sieve complexity** does not become `O(N/W)` just from using a bitset: the algorithm must still mark multiples one by one. A bitset saves marking space and can improve cache locality without eliminating algorithmic work.

### 5.3. Visited Vertex Set in Graphs

For a graph with `V` vertices assigned contiguous IDs `0..V-1`, BFS/DFS needs a `visited` set to record encountered vertices. A bitset takes ~`V/8` bytes for visited flags and marks/tests by ID in `O(1)`.

Even starting empty, a bit array pays off if `V` is moderate and many vertices may be visited. Conversely, if the graph has a vast ID space yet a query explores only a small local component, sparse storage of visited vertices can be preferable.

### 5.4. Adjacency Matrix as Bitsets

With `V` vertices, each vertex can store a `V`-bit bitset where bit `v` in row `u` is 1 iff edge `u → v` exists.

- Memory: `Θ(V²)` bits for the entire bit matrix.
- Edge test `(u,v)`: `O(1)`.
- Common-neighbor intersection of two vertices: roughly `O(V/W)` machine-word operations.

This fits **dense graphs** with many edges or workloads heavily querying neighbor intersections. On sparse graphs where `E ≪ V²`, adjacency lists storing `O(V+E)` information (in standard models) are far more economical.

## 6. When the Domain Is Sparse: Why Raw Bitsets Become Disadvantageous

### 6.1. Vast Value Range with Only a Few Active Keys

Suppose order IDs are:

```text
S = {12, 1_000_000_000, 2_000_000_000}
```

Allocating a contiguous range from 0 to 2 billion needs over **250 million bytes** just to hold three `1` bits. A `set` or sorted array holding those three keys uses vastly less memory.

Even setting `L = min(S) = 12`, domain span stays nearly 2 billion because `max(S)-min(S)+1` remains huge. **Shifting the origin does not fix massive gaps between keys.**

### 6.2. Few Elements with a Continuously Expanding Domain

If each day brings a new ID far larger than previous ones, a bitset must reallocate from `U` bits to a larger range, copy old bits, and zero-fill huge stretches. If a key smaller than `L` arrives, every existing bit's **offset must be shifted** or a more flexible representation must be designed.

Hash tables simply insert new keys; size depends on actual keys present, not integer key magnitude. Thus hash sets suit sparse, unpredictable, or non-sequential IDs.

### 6.3. Scanning All Present Elements

With `U = 10^9` and `n = 100`, scanning a raw bitset to list the 100 items must still inspect vast numbers of zero words. A hash table or array of active keys iterates roughly `100` entries.

Having `O(1)` `contains` **does not** mean every bitset operation is `O(1)`. Domain-wide operations such as full count, union/intersection, next-set-bit search, or enumeration pay costs scaling with `U`.

## 7. Bitset, Hash Set, Sorted Array, and Compressed Bitmap: How to Choose?

In the table below, `U` is possible universe values, `n` is stored values, and `W` is bits per machine word. Hash-set bounds are **expected/average under appropriate hashing assumptions**, not worst-case guarantees for arbitrary inputs.

| Criterion | Raw bitset | Hash set | Sorted key array | Adaptive compressed bitmap |
|---|---|---|---|---|
| Memory | `Θ(U)` bits | `Θ(n)` entries + buckets/metadata | `Θ(n)` keys | Depends on distribution and compression |
| `contains(x)` | `O(1)` for in-domain index | Expected `O(1)`; worst case can be high | `O(log n)` via binary search | Depends on container/index of compression |
| `add(x)` | `O(1)` when domain fixed | Amortized expected `O(1)` | `O(n)` to keep sorted | Depends on representation and container conversion |
| `discard(x)` | `O(1)` when domain fixed | Expected `O(1)` | `O(n)` worst case | Depends on representation |
| Union/intersection of two sets | `O(ceil(U/W))` in word ops | Iterate & probe by element count, expected | Merge two sorted arrays in `O(n+m)` | Depends on compression and distribution |
| Enumerate elements | `O(U/W+n)` | `O(n)` entries assuming container traversal | `O(n)` in sorted order | Depends on compression; can be efficient for sparse |
| Sorted iteration order | Natural via bit index left-to-right | Not guaranteed | Built in | Usually ordered depending on API |
| Very wide, very sparse integer domain | Usually wasteful in memory | Usually suitable | Suitable if rarely updated | Can fit; requires verification |

### 7.1. Compressed Bitmaps: Middle Ground Between Raw Bitsets and Key Lists

**Compressed bitmap** families such as **Roaring bitmaps** partition data into chunks and select different encodings per chunk: short value lists, dense bitmaps, or contiguous *runs*, depending on version and implementation.

The goal is to avoid allocating a bit for **every** element of a huge domain when only certain regions are populated, while preserving fast bitwise ops in dense chunks. When data contains long contiguous intervals, run-length encoding saves even more than listing individual keys.

Never assume "compressed bitmaps are always best": performance and footprint depend on key distribution, operation mix, compression/decompression cost, chunk size, and the concrete library. Always benchmark against **realistic data distributions**.

### 7.2. When Keys Are Not Compact Integers

For strings, UUIDs, or objects, a bitset requires an extra step **mapping keys to small integer IDs**. Assigning sequential IDs requires maintaining a bidirectional or forward mapping between external keys and IDs. That mapping's cost can exceed the bit payload itself.

Never compute `hash(key) mod U` and treat a set bit as proof that **that exact key** is present: distinct keys can collide at the same index. Using multiple hashes while accepting *false positives* is a **Bloom filter** (probabilistic structure), distinct from the exact bitset studied here.

## 8. Access Time, Resizing, and Representation Invariants

### 8.1. Invariants to Maintain

Over a fixed domain `[L,H]` with `U=H-L+1>0`, a sound bitset must satisfy:

```text
len(buffer) = ceil(U / 8) bytes
offset(x) = x - L, for L <= x <= H
bit at offset(x) = 1 if and only if x belongs to the set
padding bits outside the U valid positions are never treated as elements
if a count field exists: count = total 1 bits in domain, 0 <= count <= U
```

After a successful `add(x)`, `x`'s bit must equal 1 and all other bits stay unchanged. After `discard(x)`, `x`'s bit equals 0 and other bits stay unchanged. If tracking an element count, **increment/decrement only when the bit actually flips**, never on redundant `add` calls.

### 8.2. Static Domains vs. Expandable Domains

**Static domain:** `L` and `H` are known upfront; allocate once, index directly. Great for visited sets, compact feature flags, and predefined code filters.

**Expandable domain:** if a new key exceeds `H`, the tail can grow; if a new key falls below `L`, all existing bits may need shifting to rebase offsets. Resizing can cost `Θ(U/W)` or more depending on layout; never assume `add` is always `O(1)` when the domain is not fixed beforehand.

Also guard against integer overflow when computing `U = H-L+1` in fixed-width integer languages, and verify allocation limits before requesting memory.

### 8.3. Bitsets Differ from `bool[]` and Byte Arrays

A **boolean array** often uses one byte or more per element depending on language/container. A bitset packs **eight booleans per byte** or many bits per machine word. Hence:

```text
1,000,000 values:
- Byte array: ~1,000,000 bytes (excluding overhead)
- Bitset:     ~  125,000 bytes (excluding overhead)
```

Bitset indexing adds division/modulo and shift/mask instructions; CPUs handle those efficiently, yet updating a single bit can require a read-modify-write on the enclosing word. Under multi-threaded access, **two different bits inside the same word** can still race; proper synchronization or atomics are required. Never assume bitsets are automatically thread-safe for concurrent writes merely because logical bits differ.

## 9. Four Design Scenarios for Decision-Making

### Scenario A — Permissions for 2,048 Features

An application has 2,048 fixed feature codes; each account holds a permission set requiring fast single-permission checks and OR/AND combinations across groups.

- Domain `U=2048`; one account's bitset uses `2048/8 = 256` bytes.
- `contains` by ID is `O(1)`; combining two permission groups runs in machine words.
- If permissions also need per-account expiration timestamps or metadata, auxiliary storage is needed; bitsets only store **yes/no**.

**Suggested choice:** bitset, because feature codes are stable, compact, and frequently combined via set operations.

### Scenario B — Order IDs Reaching Billions

A service tracks 500 processed order IDs, while IDs range from 1 into the billions.

- Raw bitsets waste hundreds of MB even for 500 keys.
- Hash sets take space proportional to active IDs with expected fast lookup.
- If IDs are nearly static and sorted traversal is desired, a sorted array is also worth considering.

**Suggested choice:** hash set or sorted array depending on update frequency and ordering needs.

### Scenario C — Frequent Graph Neighbor Intersections

A graph has 10,000 sequentially numbered vertices; algorithms frequently count common neighbors of two vertices. Storing a 10,000-bit bitset per vertex:

- Each row takes ~`1,250 bytes`.
- All 10,000 rows take ~`12,500,000 bytes ≈ 11.9 MiB`, excluding overhead.
- Two rows can be ANDed and popcounted in ~`ceil(10,000/W)` machine words.

If the graph is very sparse with only a few neighbors per vertex, array-based adjacency lists or compressed structures save memory. **Edge density** and intersection query frequency drive the choice.

### Scenario D — Nearly Contiguous ID Ranges

A system enables IDs in long ranges such as 10,000–19,999 and 50,000–59,999, yet the allowed domain is vastly wider.

- Hash sets store every individual ID with per-entry overhead.
- Raw bitsets waste space on huge empty gaps outside those two ranges.
- Compressed bitmaps using *runs* or interval-set structures store ranges compactly while supporting set ops efficiently.

**Suggested choice:** evaluate a compressed bitmap or interval set; mid-range single-value insertions/lookups can sway performance.

## 10. Common Misconceptions

| Misconception | Accurate view |
|---|---|
| "A bitset with `n` elements uses `n` bits." | A raw bitset uses ~`U` bits, where `U` is the **universe** of possible values. |
| "Bitsets always beat sets because one key takes one bit." | Wide, sparse domains leave bitsets allocating vast numbers of unused `0` bits. |
| "Having millions of elements automatically suits a bitset." | Compare both `n` and `U`; millions of items can still be sparse in a massive domain. |
| "Bitsets can only hold non-negative integers." | Offset `x-L` handles negative domains too, as long as bounds are known. |
| "O(1) lookup implies enumerating elements is O(n)." | Raw bitsets typically scan the whole bit region, adding a `U/W` term. |
| "Taking large codes modulo bitset size still gives an exact set." | Two codes can collide; one bit no longer uniquely identifies a single code. |
| "Bitsets can store frequency counts." | One bit only records **presence/absence**; counts require a counting structure. |
| "Complementing a bitset flips infinitely many bits." | Complement is only meaningful over a **specified finite domain**; strip padding bits. |
| "Bitsets and byte arrays use the same memory." | Bitsets pack multiple booleans into one byte or machine word. |
| "Bitsets are always thread-safe when threads write different bits." | Bits sharing a machine word require synchronized read-modify-write operations. |
| "Compressed bitmaps are always cheaper than raw bitsets." | Compression has overhead; for dense domains, raw bitsets can outperform them. |

## 11. Self-Check Questions with Hints

**Exercise 1 — Reading density.** An integer domain from 0 to 999 has 100 distinct values present. Calculate `U`, `n`, `p`, and minimum packed bit-payload bytes.

*Hint:* `U = 1000`, `n = 100`, `p = 10%`; `ceil(1000/8) = 125` bytes.

**Exercise 2 — Sparse domain.** Set `{7, 1,000,000,007}` has only two keys. Using a bitset with `L=7` and `H=1,000,000,007`, roughly how much memory is needed? Why doesn't shifting `L` to the minimum key solve the issue?

*Hint:* `U=1,000,000,001`, needing `ceil(U/8)=125,000,001` bytes; the gap between the two keys is huge.

**Exercise 3 — Operation setup.** With `L=-3`, `H=12`, find the byte index and bit index of `x=5` assuming 8 bits per byte, least significant bit numbered 0.

*Hint:* `offset=5-(-3)=8`, `byte_index=1`, `bit_index=0`.

**Exercise 4 — Union and intersection.** Given `D={0,...,7}`, `A={0,2,4,6}`, and `B={1,2,3,6}`, list `A∪B`, `A∩B`, and `A\\B`.

*Hint:* Union is `{0,1,2,3,4,6}`; intersection is `{2,6}`; difference is `{0,4}`. Obtainable via OR/AND/AND-NOT on two bit bytes.

**Exercise 5 — Memory calculation.** Domain `U=8,000,000` holds `n=5,000` codes. How many bytes does a raw bitset take? If a sparse model assumes 24 bytes per key on average, which uses less memory **under those assumptions**?

*Hint:* Bitset takes `1,000,000` bytes; sparse model takes `5,000×24=120,000` bytes. Do not treat 24 as a universal size for every hash set.

**Exercise 6 — Complexity.** Two sets share domain `U=1,000,000`, yet each contains only 20 items. Compare intersection time using a `W=64` raw bitset versus iterating the smaller set and probing a hash set.

*Hint:* The bitset processes ~`ceil(1,000,000/64)=15,625` words; the hash set probes ~20 keys at expected constant cost each. Actual constant factors depend on the environment.

**Exercise 7 — Invariants.** A bitset's `add(x)` method increments `count` on every call, even if `x`'s bit was already 1. What is wrong?

*Hint:* `count` must equal set bits, i.e., **distinct** keys, so increment only when the bit transitions from 0 to 1.

**Exercise 8 — Expanding domains.** A bitset stores `[100,199]` and then receives `x=-10^9`. What happens if you insist on keeping a contiguous integer range? When should you switch to a hash set or compressed bitmap?

*Hint:* Accommodating the new key requires expanding and shifting offsets, potentially ballooning memory; with few scattered keys, switch to a sparse structure.

**Exercise 9 — Graphs.** With `V=100,000` vertices and only `E=150,000` edges, why is a `V×V` bitset adjacency matrix likely unsuitable despite O(1) edge checks?

*Hint:* The matrix takes ~`V²/8 ≈ 1.25` billion bytes of bit payload, whereas adjacency lists store information proportional to `V+E` (details vary by directed/undirected representation).

**Exercise 10 — Choosing a representation.** An ID set mostly consists of hundreds of contiguous integer intervals within a billion-value universe. Propose two storage options and name the operations that differentiate them.

*Hint:* Run-compressed bitmaps or interval sets; benchmark membership queries, interval union/intersection, and mid-interval insert/delete frequency on realistic data.

---

**Key takeaway:** Raw bitsets consume roughly **`U/8` bytes** to represent a set over a `U`-value universe, regardless of the `n` elements currently stored. When the domain is compact and dense—or when **OR/AND/XOR** operations dominate—bitsets excel in both memory and CPU efficiency. When the domain is wide and active values are sparse, **hash sets, sorted arrays, or compressed bitmaps** are usually better fits. To decide soundly, compute `U`, `n`, density `n/U`, and the costs of the **operations actually required**.
