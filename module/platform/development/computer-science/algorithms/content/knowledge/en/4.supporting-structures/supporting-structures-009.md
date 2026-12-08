# Bitsets and Bit-Level Set Representation

> **Topic:** Computer Science Algorithms → Supporting Structures.  
> **Objective:** Understand how to map a finite set onto bits, perform set operations accurately and quickly, choose among `long`, `BitSet`, `BigInteger`, and other structures in Java 17+, and apply bitsets to subset enumeration, graphs, and dynamic programming.

## 1. What problem does a bitset solve?

Suppose we want to store a set of distinct elements drawn from a **finite universe** `U = {0, 1, ..., n-1}`. Instead of keeping a list of indices belonging to the set, we assign **one bit** to each element `i`:

- Bit `i` is `1` ⇔ element `i` is in the set.
- Bit `i` is `0` ⇔ element `i` is not in the set.

This is a **bitset** (a set represented by bits). When the entire universe is small, the bits fit into a single 32- or 64-bit integer called a **bitmask**. For larger universes, a bitset spans multiple consecutive machine words. Both represent sets conceptually; they differ in scalability and API.

With `U = {0, 1, 2, 3, 4, 5, 6, 7}`, the set `A = {1, 3, 5}` has bits `1, 3, 5` set:

```text
Bit index:    7 6 5 4 3 2 1 0
State of A:   0 0 1 0 1 0 1 0
Binary:       00101010
Numeric val:  2^5 + 2^3 + 2^1 = 42
```

Bit `0` is the least significant bit (rightmost in binary notation). Keep bit numbering conventions consistent; flipping bit direction causes bugs even when `&` or `|` expressions look right.

**Algorithmic significance:** union, intersection, difference, and symmetric difference on sets execute across **many elements simultaneously** via CPU bitwise instructions. For large universes that are not overly sparse, this is a highly effective supporting structure.

**Modeling constraint:** a standard bitset encodes only **membership**, not multiplicity. If a value appears 5 times, setting its bit still only records "present." To store counts, use frequency arrays, maps, or another structure.

## 2. Set operations mapped to bitwise operations

Let `A` and `B` be two sets over the **same universe and bit numbering**. The following correspondences hold bit by bit:

| Set operation | Bitwise expression | Meaning for element `i` |
|---|---|---|
| Union `A ∪ B` | `a | b` | In `A` **or** `B` |
| Intersection `A ∩ B` | `a & b` | In **both** |
| Difference `A \ B` | `a & ~b` | In `A`, not in `B` |
| Symmetric difference `A △ B` | `a ^ b` | In **exactly one** of the two |
| Complement `U \ A` | `~a & universeMask` | Not in `A`, within `U` |
| Disjointness check | `(a & b) == 0` | No elements in common |
| Subset check | `(a & ~b) == 0` | Every element of `A` is in `B` |
| Equality check | `a == b` | Corresponding membership bits match |

In the table, `a` and `b` are **set bitmasks**, not element counts. Bitwise operators `&`, `|`, `^`, `~` differ from short-circuit logical operators `&&`, `||` used for `boolean` values.

Example:

```text
A = {1,3,5}       00101010
B = {3,4}         00011000
---------------------------------
A | B             00111010 = {1,3,4,5}
A & B             00001000 = {3}
A & ~B            00100010 = {1,5}
A ^ B             00110010 = {1,4,5}
```

### 2.1. Why are these operations correct?

It suffices to check **an arbitrary single bit**, because bit positions operate independently. Let `a_i` and `b_i` be the two corresponding bits:

- `a_i | b_i` equals `1` when at least one bit is `1` → matches union.
- `a_i & b_i` equals `1` when both bits are `1` → matches intersection.
- `a_i & ~b_i` equals `1` when `a_i = 1`, `b_i = 0` → matches set difference.
- `a_i ^ b_i` equals `1` when the two bits differ → matches symmetric difference.

Since the reasoning holds for every position `i`, the full bitset accurately computes set operations. This is also how to prove bitset optimizations: **verify bit-by-bit equivalence** rather than testing only a few numeric examples.

### 2.2. Complements always require a universe bound

`~a` flips **every bit in the integer type**, including bits beyond valid universe elements. If `U = {0, ..., 5}`, the complement of `{1, 3, 5}` must be `{0, 2, 4}`. On a `long`, `~a` also flips bits `6..63`. You must mask down to the lowest six bits using a `universeMask`.

For `0 <= n < 64`, `(1L << n) - 1` works. **The case `n = 64` must be handled separately** as `-1L`, because Java masks shift counts to 6 bits for `long`: `1L << 64` evaluates to `1L << 0`, not a 65-bit number. An empty universe `n = 0` has universe mask `0`.

## 3. Bitmasks in Java 17: `int` and `long`

Java provides integer bitwise operators:

- `&`, `|`, `^`, `~`: AND / OR / XOR / bitwise NOT.
- `<<`: left shift; `1L << i` creates a single bit at index `i` for `0 <= i < 64`.
- `>>`: **signed** right shift; preserves the sign bit.
- `>>>`: **unsigned** right shift; fills high bits with `0`.
- `Integer.bitCount(x)`, `Long.bitCount(x)`: count set (`1`) bits.
- `Long.numberOfTrailingZeros(x)`: count consecutive trailing `0` bits from LSB; for `x != 0`, this gives the lowest set bit's index.

`int` has **32 bits**; `long` has **64 bits**. Writing `1 << i` shifts an `int`; only `1L << i` shifts a `long`. For a set of up to 64 elements indexed `0..63`, `long` works cleanly, though the numeric value becomes **negative** when bit `63` is set. That **does not indicate an empty set or invalid data**: membership bits remain valid.

### 3.1. Single-element operations

Given `long mask` and valid index `i`:

```java
long bit = 1L << i;          // Single bit for element i
mask |= bit;                 // Add i
mask &= ~bit;                // Remove i
mask ^= bit;                 // Toggle i
boolean exists = (mask & bit) != 0L; // Check membership of i
```

Operations on `long` cost `O(1)` under the fixed-word machine model. When `n > 64`, you cannot simply shift past `63` to gain extra positions; use multiple machine words or `BitSet`.

### 3.2. Runnable example: set operations

Save as **BitMaskSetDemo.java**:

```java
import java.util.StringJoiner;

public class BitMaskSetDemo {
    static long bit(int index) {
        if (index < 0 || index >= 64) {
            throw new IllegalArgumentException("Bit index must be 0..63");
        }
        return 1L << index;
    }

    static long universeMask(int n) {
        if (n < 0 || n > 64) {
            throw new IllegalArgumentException("Universe size must be 0..64");
        }
        return n == 64 ? -1L : (1L << n) - 1L;
    }

    static boolean contains(long mask, int index) {
        return (mask & bit(index)) != 0L;
    }

    static String asSet(long mask, int universeSize) {
        StringJoiner joiner = new StringJoiner(", ", "{", "}");
        for (int i = 0; i < universeSize; i++) {
            if (contains(mask, i)) {
                joiner.add(Integer.toString(i));
            }
        }
        return joiner.toString();
    }

    public static void main(String[] args) {
        int n = 6;
        long a = bit(1) | bit(3) | bit(5);
        long b = bit(3) | bit(4);

        System.out.println("A = " + asSet(a, n));
        System.out.println("B = " + asSet(b, n));
        System.out.println("Union = " + asSet(a | b, n));
        System.out.println("Intersection = " + asSet(a & b, n));
        System.out.println("A minus B = " + asSet(a & ~b, n));
        System.out.println("Xor = " + asSet(a ^ b, n));
        System.out.println("Complement(A) = "
                + asSet(~a & universeMask(n), n));
        System.out.println("B has 5 = " + contains(b, 5));
        System.out.println("A count = " + Long.bitCount(a));
        System.out.println("Bit 63 count = " + Long.bitCount(bit(63)));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 BitMaskSetDemo.java
java BitMaskSetDemo
```

Output:

```text
A = {1, 3, 5}
B = {3, 4}
Union = {1, 3, 4, 5}
Intersection = {3}
A minus B = {1, 5}
Xor = {1, 4, 5}
Complement(A) = {0, 2, 4}
B has 5 = false
A count = 3
Bit 63 count = 1
```

`Long.bitCount(bit(63))` equals `1` even though the `long` value is negative. Therefore never write `mask > 0` to test non-emptiness; use `mask != 0L`.

**Bound note:** `asSet` loops from `0` to `universeSize - 1`, taking `O(n)` to **format** the set. The bitwise `|`, `&`, `^`, `~` operations on `long` themselves remain `O(1)`.

## 4. Java `BitSet`: sets larger than one machine word

`java.util.BitSet` is a bit container that **grows on demand**. Elements are identified by non-negative `int` indices. `BitSet` fits universes of hundreds, thousands, or millions of indices that are dense enough for bit representation.

Common methods:

| API | Effect | Notes |
|---|---|---|
| `set(i)` | Set bit `i` | May expand backing storage |
| `get(i)` | Return `true` if bit `i` is set | Non-negative index |
| `clear(i)` | Clear bit `i` | Does not shift indices as in an ordered list |
| `flip(i)` | Toggle bit `i` | `0 → 1` or `1 → 0` |
| `set(from, to)` | Set bits in `[from, to)` | Right endpoint **excluded** |
| `clear(from, to)` / `flip(from, to)` | Clear/toggle a range of bits | Also uses half-open intervals |
| `or(other)` | Union | **Mutates the receiver object** |
| `and(other)` | Intersection | **Mutates the receiver object** |
| `andNot(other)` | Set difference | **Mutates the receiver object** |
| `xor(other)` | Symmetric difference | **Mutates the receiver object** |
| `cardinality()` | Count `1` bits | Number of elements in the set |
| `nextSetBit(start)` | Index of next `1` bit | Returns `-1` if none exists |
| `nextClearBit(start)` | Index of next `0` bit | Not bounded by problem universe automatically |
| `length()` | Highest set bit index + 1 | Returns `0` when all bits are `0` |
| `size()` | Allocated storage capacity in bits | **Not** the set's element count |
| `clone()` | Copy the bitset | Useful when avoiding mutation of source data |

`new BitSet(1000)` only provides an *initial capacity hint*; it **does not set 1,000 bits**. `length()`, `size()`, and `cardinality()` measure different concepts; use `cardinality()` to count elements.

### 4.1. Mutability of operations

`a.or(b)`, `a.and(b)`, `a.andNot(b)`, and `a.xor(b)` **mutate `a` in place**. If `a` is still needed afterward, clone it first:

```java
BitSet union = (BitSet) a.clone();
union.or(b);
```

Writing `BitSet union = a;` makes `union` and `a` point to the **same object**; modifying `union` mutates `a`. This is a frequent bug when a bitset acts as a reusable cache or state.

### 4.2. Runnable example: union, intersection, difference, and bounded complement

Save as **BitSetOperationsDemo.java**:

```java
import java.util.BitSet;

public class BitSetOperationsDemo {
    static BitSet of(int... indices) {
        BitSet result = new BitSet();
        for (int index : indices) {
            result.set(index);
        }
        return result;
    }

    public static void main(String[] args) {
        int universe = 12; // Valid elements: 0..11.
        BitSet a = of(1, 3, 8);
        BitSet b = of(3, 9);

        BitSet union = (BitSet) a.clone();
        union.or(b);

        BitSet intersection = (BitSet) a.clone();
        intersection.and(b);

        BitSet difference = (BitSet) a.clone();
        difference.andNot(b);

        BitSet xor = (BitSet) a.clone();
        xor.xor(b);

        BitSet complement = (BitSet) a.clone();
        complement.flip(0, universe);

        System.out.println("A: " + a);
        System.out.println("B: " + b);
        System.out.println("A | B: " + union);
        System.out.println("A & B: " + intersection);
        System.out.println("A minus B: " + difference);
        System.out.println("A ^ B: " + xor);
        System.out.println("Not A in [0,12): " + complement);
        System.out.println("A cardinality: " + a.cardinality());
        System.out.println("A length: " + a.length());
        System.out.println("Next bit from 4: " + a.nextSetBit(4));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BitSetOperationsDemo.java
java BitSetOperationsDemo
```

Output:

```text
A: {1, 3, 8}
B: {3, 9}
A | B: {1, 3, 8, 9}
A & B: {3}
A minus B: {1, 8}
A ^ B: {1, 8, 9}
Not A in [0,12): {0, 2, 4, 5, 6, 7, 9, 10, 11}
A cardinality: 3
A length: 9
Next bit from 4: 8
```

`flip(0, universe)` flips only the bits inside the **declared universe**. Use this for complement only when `a` contains no elements outside the universe; otherwise normalize or validate index bounds first.

### 4.3. Iterating over set bits

You can scan the entire universe with `get(i)`, yet for sparse sets `nextSetBit` skips unset positions:

```java
for (int i = bits.nextSetBit(0);
     i >= 0 && i < universeSize;
     i = bits.nextSetBit(i + 1)) {
    System.out.println(i);
}
```

This snippet illustrates a small valid `universeSize`. If `Integer.MAX_VALUE` could ever be set, `i + 1` would overflow; exit the loop before incrementing at `Integer.MAX_VALUE`. In ordinary applications, enforce max index bounds against the problem domain.

`BitSet` has no `shiftLeft` method like integer types or `BigInteger`; do not confuse `get(from, to)` (which extracts a bit slice re-indexed to `0`) with shifting an entire bitset upward.

## 5. Iterating set bits faster than scanning all 64 positions

For a `long mask`, two bit tricks are useful:

- `mask & -mask` isolates the **lowest set bit** (as a single-bit mask).
- `mask & (mask - 1)` clears the **lowest set bit**.

Why: in two's complement, subtracting `1` flips all trailing zeros below the lowest `1` bit and clears that lowest `1` bit; ANDing with the original `mask` preserves all higher `1` bits while clearing the lowest one. This holds even when the sign bit of `long` is set.

Save as **BitIterationDemo.java**:

```java
public class BitIterationDemo {
    public static void main(String[] args) {
        long mask = (1L << 0) | (1L << 2) | (1L << 63);
        System.out.println("Count: " + Long.bitCount(mask));

        long remaining = mask;
        while (remaining != 0L) {
            int index = Long.numberOfTrailingZeros(remaining);
            System.out.println("Set bit: " + index);
            remaining &= remaining - 1L;
        }
    }
}
```

```bash
javac -encoding UTF-8 BitIterationDemo.java
java BitIterationDemo
```

```text
Count: 3
Set bit: 0
Set bit: 2
Set bit: 63
```

The loop runs exactly `k` steps where `k` is the number of set bits, taking `O(k)` instead of scanning all 64 positions. For fixed-width bitmasks both are constant-bounded, yet this technique is particularly helpful in state traversal and sparse masks.

**Never call `Long.numberOfTrailingZeros(0L)` to obtain an element index:** Java returns `64` for `0`, not a valid element index. Always check `remaining != 0L` before reading the index.

## 6. Enumerating subsets and combinatorial states

A `mask` represents a subset of `n` elements. When `n` is small enough for exhaustive traversal, there are `2^n` states.

### 6.1. Iterating all subsets of `n` elements

With `0 <= n <= 20` in practical demos (larger `n` requires re-evaluating time and space):

```java
int n = 4;
int limit = 1 << n;
for (int mask = 0; mask < limit; mask++) {
    // Each mask represents a unique subset of {0,1,2,3}.
}
```

Because each element has two choices ("include" or "exclude"), the mapping between subsets and `n`-bit strings is one-to-one. The loop enumerates all `2^n` states. Checking every bit inside each mask takes `O(n · 2^n)`; processing each mask in `O(1)` takes `O(2^n)`.

**Caution:** `1 << n` is a 32-bit `int` shift; for `n >= 31`, `limit` overflows or becomes negative. `1L << n` extends shifts to 64 bits, though it does not make `2^n` time feasible for large `n`. Java masks shift counts to 5 bits for `int` and 6 bits for `long`, so `1 << 32` equals `1 << 0`.

### 6.2. Iterating all submasks of a given mask

Given a `mask` with `k` set bits, all **subsets** of `mask` can be enumerated via:

```java
int mask = 0b10110; // Set {1,2,4}.
for (int sub = mask; ; sub = (sub - 1) & mask) {
    // Process sub: sub is a subset of mask, including mask and 0.
    if (sub == 0) {
        break;
    }
}
```

`(sub - 1) & mask` visits submasks in strictly descending numeric order. Check `sub == 0` **after processing** so the empty subset is included; forgetting to break causes `(0 - 1) & mask` to wrap back to `mask`.

For `mask = 0b10110` (three set bits), the order is:

```text
10110, 10100, 10010, 10000, 00110, 00100, 00010, 00000
```

There are `2^k` submasks. Looping over **all masks** of `n` elements and all `sub ⊆ mask` visits `3^n` `(mask, sub)` pairs: each element is either outside `mask`, in `mask` but not `sub`, or in both.

### 6.3. Bitmask DP

Many optimization problems index DP state by chosen set: `dp[mask]` stores the minimum cost after selecting subset `mask`. When the last chosen element matters too, use `dp[mask][last]`.

A classic example is subset DP for the Traveling Salesperson Problem (*Held–Karp*): `mask` tracks visited cities and `last` tracks the current city. A standard implementation has `O(n · 2^n)` states and `O(n² · 2^n)` transitions, making it practical only for relatively small `n`.

**Key takeaway:** a bitmask compresses state representation; it **does not reduce the `2^n` state count by itself**. Its advantage lies in fast, compact, exact membership tests, additions, and removals.

## 7. Bitsets in the Subset Sum problem

Given non-negative integer weights `w1, ..., wn`, each usable **at most once**, determine which sums are achievable.

Idea: bit `s` is set ⇔ some subset of processed items sums to `s`. Initially only sum `0` is reachable, so only bit `0` is set:

```text
reachable = ...00001      (bit 0 set)
```

When considering an item of weight `w`, the new reachable sums are:

1. **Skip the item:** existing sums, represented by `reachable`.
2. **Take the item:** every prior sum `s` produces `s + w`, represented by `reachable << w`.

Hence the transition is:

`newReachable = reachable OR (reachable << w)`.

The OR must use the **state before adding the item**, otherwise the same item could accidentally be reused multiple times.

### 7.1. Java 17: using `BigInteger` for bit shifting

`BigInteger` provides `shiftLeft`, `or`, and `testBit`; its instances are **immutable**, making it clean for expressing the recurrence above. With non-negative numbers only, bit `s` maps directly to sum `s`.

Save as **SubsetSumBitsDemo.java**:

```java
import java.math.BigInteger;

public class SubsetSumBitsDemo {
    public static void main(String[] args) {
        int[] weights = {3, 5, 8};
        BigInteger reachable = BigInteger.ONE; // Only sum 0.

        for (int weight : weights) {
            if (weight < 0) {
                throw new IllegalArgumentException("Weights must be nonnegative");
            }
            reachable = reachable.or(reachable.shiftLeft(weight));
        }

        int[] targets = {0, 3, 4, 5, 8, 11, 13, 16};
        for (int target : targets) {
            System.out.println(target + " -> " + reachable.testBit(target));
        }
    }
}
```

```bash
javac -encoding UTF-8 SubsetSumBitsDemo.java
java SubsetSumBitsDemo
```

```text
0 -> true
3 -> true
4 -> false
5 -> true
8 -> true
11 -> true
13 -> true
16 -> true
```

Subsets of `{3, 5, 8}` produce sums `0, 3, 5, 8, 11, 13, 16`; sum `8` can arise from `{8}` or `{3, 5}`, yet bit `8` simply stays `1`.

### 7.2. Why is the transition correct?

Assume inductively that before processing the next item, `reachable` encodes the **exact** set of sums achievable from prior items. Any subset formed after adding `w` falls into one of two cases:

- Excludes `w` → its sum is an already-set bit.
- Includes `w` → removing `w` leaves a subset of prior items summing to `s`, so the new sum `s + w` appears in the left-shifted mask.

Both cases cover all possibilities without creating invalid sums; ORing produces the exact new reachable set. This shows a bitset **accelerating dynamic programming**, not an independent trick replacing a DP correctness proof.

### 7.3. Complexity and applicability limits

Let `W` be the sum of all weights, `n` the item count, and `wordBits` the machine word width (typically 32 or 64). Under a word-parallel model, OR/shifting a bitset of length up to `W + 1` takes roughly `O(W / wordBits)` word operations per item, totaling `O(n · W / wordBits)` word operations and `O(W / wordBits)` words of storage, aside from library copy-allocation costs.

This is a **pseudo-polynomial** algorithm in the value of `W`: if weights are huge despite having few digits, the required bit length becomes huge too. `BigInteger` is not optimal for every dataset.

Java's `BitSet` lacks a built-in full-bitset shift. You can implement word-level shifting yourself or use `BigInteger` as above. If updating a `boolean[]` or `BitSet` **in place** for 0/1 subset sum, iterate sum `s` in **descending order** to avoid reusing the current item. Unbounded item variants use a different loop direction.

## 8. Applications in graphs, filtering, and set intersections

### 8.1. Bitset adjacency lists

For a graph with `V` vertices numbered `0..V-1`, let `neighbors[u]` be the bitset of vertices adjacent to `u`. Then:

- Check edge `u → v`: `neighbors[u].get(v)` (single bit read).
- Find common neighbors of `u` and `v`: clone bitset then `and`.
- Count common neighbors: call `cardinality()` after intersection.
- Combine visited or candidate sets: use `or`/`andNot`.

Snippet illustrating **common-neighbor intersection** (helper fragment, not a standalone program):

```java
BitSet common = (BitSet) neighbors[u].clone();
common.and(neighbors[v]);
int numberOfCommonNeighbors = common.cardinality();
```

On **dense** graphs, bitset adjacency saves work compared to scanning individual list elements when intersecting neighborhoods. On **very sparse** graphs with large `V`, adjacency lists or hash sets use far less memory.

A bitset adjacency matrix takes roughly `V²` bits to cover all vertex pairs, excluding object overhead. Sparse adjacency lists scale with vertices and edges, so choose based on actual data density.

### 8.2. Attribute filtering over ID sets

Suppose each object attribute has a bitset of IDs possessing that attribute. A query:

> "Has attributes X and Y, but not Z"

can be computed as `X AND Y AND NOT Z`. Bitsets combine multi-condition filters in bulk and count matches via bit population counts. However, every object requires a **stable index**; if IDs are strings or huge integers, map ID → 0-based index via a dictionary or coordinate compression.

### 8.3. Problems that commonly benefit

- Sieve of Eratosthenes: marking integers as prime/composite with a bitset.
- Finding common elements across multiple lists over a known universe.
- Subset DP and duplicate state tracking.
- Compact `visited` states over small universes.
- Graph algorithms using neighbor bitsets for intersection/counting.
- Bulk boolean filtering when indices are sufficiently dense.

These applications still require **analyzing the full algorithm**; never conclude total time is `O(1)` merely because each step uses an `&` operation.

## 9. Cost analysis: is a bitset truly more efficient?

Let:

- `U` be the universe size.
- `k` be the actual number of elements in the set, `0 <= k <= U`.
- `w` be bits per machine word (typically 64 in theoretical analysis).

| Structure | Conceptual space | Membership query | Union/intersection of two sets |
|---|---|---|---|
| `long` (`U ≤ 64`) | 64 bits | `O(1)` | `O(1)` |
| Multi-word bitset | ~`U` bits + overhead | `O(1)` within allocated words; `set` may grow storage | `O(ceil(U / w))` for full scan |
| `boolean[U]` | One boolean slot per index; JVM size varies | `O(1)` | `O(U)` element-wise work |
| `HashSet<Integer>` | Proportional to `k` + hash/object overhead | Expected `O(1)` | Typically iterates/probes by element count |
| Sorted index list | Proportional to `k` | Binary search `O(log k)` | Merge two sorted lists `O(kA + kB)` |

Table entries reflect **algorithmic** complexity; real runtime depends on allocation, active word count, and library implementation. `BitSet` expands dynamically when high bits are set; a `set(i)` beyond current capacity may allocate and copy, so not every call has a fixed worst-case bound.

**Sparse data example:** the set `{7, 1_000_000_000}` has only two elements yet spans a huge universe. Indexing directly into a `BitSet` at one billion wastes vast memory; `HashSet<Integer>` or coordinate compression to `{0, 1}` is far better.

**Do not confuse speed with memory:** bitsets are often fast when combining dense sets via word-level parallelism, yet for a few queries on a vast sparse universe, representation overhead outweighs the gains.

## 10. Common Java pitfalls

### 10.1. Wrong shift type and invalid shift counts

```java
long wrong = 1 << 40;  // Shift runs on int: 40 & 31 = 8.
long right = 1L << 40; // Proper long shift, bit index 40.
```

Java uses only the lowest 5 bits of the shift distance for `int` and the lowest 6 bits for `long`. Hence `1L << 64` equals `1L`, and `1 << 32` equals `1`. Validate indices before shifting.

### 10.2. Mistaking the sign bit for invalid data

`1L << 63` produces a negative `long`, yet it is **precisely** the mask for bit `63`. Bitwise `&`, `|`, `^`, and `Long.bitCount` still operate bitwise. If comparing two masks in **unsigned order**, use `Long.compareUnsigned`; if merely testing non-emptiness, use `mask != 0L`.

### 10.3. Flipping all bits without masking the universe

`~mask` flips bits outside `0..U-1` as well. When only `n` elements are valid, use `(~mask) & universeMask(n)` for `long`, or `bitset.flip(0, n)` for domain-bounded `BitSet`.

### 10.4. Confusing reference assignment with cloning

```java
BitSet a = new BitSet();
BitSet alias = a;
alias.set(3); // a also gets bit 3 because alias and a reference the same object.
```

For two independent objects, use `(BitSet) a.clone()`.

### 10.5. Confusing `size`, `length`, and `cardinality`

- `cardinality()` is the number of `1` bits.
- `length()` is the highest set bit index plus one, or `0` if empty.
- `size()` is the allocated storage capacity in bits, which can exceed `length()` and usually differs from `cardinality()`.

Use `cardinality()` to count set elements.

### 10.6. Losing frequency or order information

A bitset stores only **presence/absence**; it retains neither insertion order nor multiplicity. If a problem requires "appeared 3 times" or source traversal order, store additional metadata.

### 10.7. Mixing incompatible index mappings

If bit `5` in set `A` means "Customer X" while bit `5` in set `B` means "Customer Y", `A & B` is semantically invalid. Maintain a single consistent dictionary mapping elements to indices.

### 10.8. Sharing a mutable `BitSet` across threads

`BitSet` provides no thread-safety guarantees for concurrent writes. If multiple threads read or mutate concurrently, add synchronization, partition data, or publish immutable snapshots.

## 11. Practice checks with short exercises

**Exercise 1.** In universe `U = {0, ..., 7}`, let `X = {0, 2, 5}` and `Y = {2, 6}`. Compute union, intersection, `X \ Y`, and symmetric difference.

**Answer:** `X ∪ Y = {0, 2, 5, 6}`; `X ∩ Y = {2}`; `X \ Y = {0, 5}`; `X △ Y = {0, 5, 6}`.

**Exercise 2.** What is the complement of `X = {0, 2, 5}` in `U = {0, ..., 7}`?

**Answer:** `{1, 3, 4, 6, 7}`. Writing `~maskX` on a `long` without masking the universe incorrectly flips bits outside `U`.

**Exercise 3.** How many subsets does `mask = 0b10110` have, including the empty set?

**Answer:** `mask` has three `1` bits (positions `1, 2, 4`), so there are `2^3 = 8` subsets. The submask loop in Section 6 enumerates all 8.

**Exercise 4.** What are the initial `cardinality()` and `length()` of `new BitSet(1024)`?

**Answer:** both are `0`, because no bits are set. `size()` reflects allocated capacity, not set bits.

**Exercise 5.** Why can't `reachable |= reachable << w` be written verbatim using Java's `BitSet`?

**Answer:** `BitSet` has neither a full-bitset shift operator nor a `|=` operator like integers. Use immutable `BigInteger` as shown or implement custom word-level shift/OR, ensuring each item is applied only once.

**Exercise 6.** You have `V = 100_000` vertices but only a few hundred edges. Should you allocate `V` bitsets of size `V` to store the full adjacency matrix?

**Hint:** consider an adjacency list because the graph is extremely sparse. Setting scattered high bits expands bitsets significantly; a full matrix requires roughly `V²` bits (~1.25 GB before object overhead), unjustified for a few hundred edges.

## 12. Selection and verification checklist

When encountering a problem involving sets of elements or boolean states, ask sequentially:

1. **What is the universe?** Can every element map stably to a non-negative index?
2. **Is the universe small or dense enough?** Up to 64 elements can use `long`; larger dense universes can use `BitSet`, or sparse structures if needed.
3. **What are the primary operations?** Heavy unions/intersections/differences/membership counts favor bitsets. A few scattered elements favor `HashSet` or lists.
4. **Is it truly a plain set?** If frequencies, ordering, or per-element payloads are needed, a bitset alone is insufficient.
5. **Are index and universe bounds explicit?** Check `n = 0`, `n = 64`, bit `63`, complements, and out-of-range indices.
6. **Are objects reused?** On `BitSet`, combining methods mutate the receiver; clone when source data must stay intact.
7. **Account for costs in the right domain:** distinguish actual element count `k`, universe width `U`, machine word count `ceil(U / w)`, and state count `2^n`.
8. **Prove correctness:** argue bit-by-bit for set operations; for bitset DP, prove include/exclude cases cover every solution.
9. **Test boundary cases:** empty set, full universe, disjoint sets, identical sets, element `0`, highest element, and huge sparse universes.

**Takeaway:** A bitset is a **bit-level representation and manipulation of finite sets** that exploits machine-word parallelism. It excels when indices have clear bounds and bulk membership operations dominate; choosing the right structure still depends on scale, sparsity, metadata needs, and correctness of the enclosing algorithm.
