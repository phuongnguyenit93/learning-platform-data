# Union, Intersection, Difference, and Element Counting Using Bit Operations

Suppose a system repeatedly asks: "How many common members do two user groups share?", "Which permissions are granted to role A but not role B?", or "How many common neighbors do vertices `u` and `v` share in a graph?". When elements come from a finite, indexable universe, we can represent each set as a **bit sequence** and perform set operations using concise bitwise operations.

This lesson belongs to the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module studies arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; how to maintain invariants, execute operations, and analyze time and memory complexity to select suitable representations. Here, the goal is to understand both the **mathematical meaning** and the **execution cost** of union, intersection, difference, and element counting over bit representations.

After this lesson, you will be able to:

- Represent a subset of a finite universe with a **bitset/bitmask** using a consistent element-to-bit-position mapping.
- Compute **union** with OR, **intersection** with AND, **difference** with AND combined with NOT, and **symmetric difference** with XOR.
- Count elements using **population count** (`popcount`); test membership, subset relationships, and disjointness.
- Handle complement properly within a **finite universe**, especially with arbitrary-width integers like Python `int`.
- Write and read Python and C++ `std::bitset` examples, and analyze machine-word counts when sets span multiple words.
- Compare bitsets against hash sets or element lists by domain size, density, and operation frequency.

## 1. From Mathematical Sets to Bit Sequences

### 1.1. Element Universe and Mapping

Suppose the **universe** is:

\[
U=\{0,1,2,3,4,5,6,7\}.
\]

A set `A ⊆ U` is represented by an 8-bit sequence \(b_7b_6\ldots b_1b_0\). We adopt:

\[
b_i=\begin{cases}
1 & \text{if }i\in A,\\
0 & \text{if }i\notin A.
\end{cases}
\]

**Bit `i` determines whether element `i` belongs to the set.** In standard binary notation, bit `0` (least significant bit, `LSB`) sits on the **right** and bit `7` sits on the left. Thus binary display reads right-to-left relative to increasing indices.

When actual elements are names or codes, define a fixed mapping `id(element) -> i`, e.g., `"read" -> 0`, `"write" -> 1`, `"delete" -> 2`. Two bitsets can only be combined when they share **the same universe and index-assignment rule**. You cannot directly OR two bit sequences if one assigns bit `2` to "delete" while the other assigns bit `2` to "admin".

### 1.2. Setting a Bit Adds an Element to the Set

In an integer `mask`, bit `i` has value `2^i`. We have:

\[
\operatorname{mask}(A)=\sum_{i\in A}2^i.
\]

Example `A = \{0,2,3,6\}`:

```text
Bit position: 7 6 5 4 3 2 1 0
A membership: 0 1 0 0 1 1 0 1

A = 0b01001101 = 64 + 8 + 4 + 1 = 77 = 0x4D
```

With `B = \{1,2,6,7\}`:

```text
Bit position: 7 6 5 4 3 2 1 0
B membership: 1 1 0 0 0 1 1 0

B = 0b11000110 = 128 + 64 + 4 + 2 = 198 = 0xC6
```

Under this representation, a finite set becomes a **vector of 0/1 values**. Updating or querying the set maps to operations on specific bit positions.

## 2. Four Fundamental Bit Operations

For two bits `a` and `b`, operations produce results according to the truth table below:

| `a` | `b` | `a AND b` | `a OR b` | `a XOR b` |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

- **AND** (`&`): result bit is 1 when **both** input bits are 1.
- **OR** (`|`): result bit is 1 when **at least one** input bit is 1.
- **XOR** (`^`): result bit is 1 when **exactly one** input bit is 1.
- **NOT** (`~`): flips every 0 to 1 and 1 to 0; you must bound **the valid bit-domain width** before interpreting it as set complement.

These operations apply **simultaneously and independently per bit position** across two bit sequences of equal width, making them a natural fit for set operations.

### 2.1. Union: Bitwise OR

The union of two sets contains every element in at least one set:

\[
A\cup B=\{x\in U\mid x\in A\;\lor\;x\in B\}.
\]

Bitset expression: `mask(A ∪ B) = a | b`. At position `i`, the OR bit is 1 exactly when `i` is in `A` or `B`.

### 2.2. Intersection: Bitwise AND

The intersection contains elements present in both sets:

\[
A\cap B=\{x\in U\mid x\in A\;\land\;x\in B\}.
\]

Bitset expression: `mask(A ∩ B) = a & b`. The AND bit is 1 exactly when both sets contain the element.

### 2.3. Difference: AND with NOT

The difference `A ∖ B` contains elements in `A` that are **not** in `B`:

\[
A\setminus B=\{x\in U\mid x\in A\;\land\;x\notin B\}.
\]

Expression: `mask(A ∖ B) = a & ~b`. Read the intent left-to-right: keep the 1 bits of `a` at positions where `b` has 0 bits.

**Difference is not commutative:** `A ∖ B` generally differs from `B ∖ A`. Computing difference via `a ^ b` is wrong because XOR also retains elements belonging only to `B`.

### 2.4. Symmetric Difference: XOR

Symmetric difference contains elements belonging to exactly one of the two sets:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Expression: `mask(A △ B) = a ^ b`. Whenever an element appears in both sets, XOR produces 0 and excludes it.

**Complement** `U ∖ A` uses `~a` **constrained to exact `|U|` bits**. This differs from relative difference `A ∖ B`; domain-width bounding is detailed in section 4.

## 3. Worked Hand Example: Union, Intersection, Difference, and Symmetric Difference

Let:

```text
U = {0, 1, 2, 3, 4, 5, 6, 7}
A = {0, 2, 3, 6}
B = {1, 2, 6, 7}

Bit pos:    7 6 5 4 3 2 1 0
A:          0 1 0 0 1 1 0 1  = 0b01001101 = 0x4D
B:          1 1 0 0 0 1 1 0  = 0b11000110 = 0xC6
-----------------------------------------------------
A OR B:     1 1 0 0 1 1 1 1  = 0b11001111 = 0xCF
A AND B:    0 1 0 0 0 1 0 0  = 0b01000100 = 0x44
A AND ~B:   0 0 0 0 1 0 0 1  = 0b00001001 = 0x09
B AND ~A:   1 0 0 0 0 0 1 0  = 0b10000010 = 0x82
A XOR B:    1 0 0 0 1 0 1 1  = 0b10001011 = 0x8B
```

Resulting sets:

| Set operation | Bit expression | Resulting elements | Element count |
| --- | --- | --- | ---: |
| `A ∪ B` | `a OR b` | `{0,1,2,3,6,7}` | 6 |
| `A ∩ B` | `a AND b` | `{2,6}` | 2 |
| `A ∖ B` | `a AND (NOT b)` | `{0,3}` | 2 |
| `B ∖ A` | `b AND (NOT a)` | `{1,7}` | 2 |
| `A △ B` | `a XOR b` | `{0,1,3,7}` | 4 |

If a program outputs `A ∖ B = {1,7}`, it reversed the operands. If the union includes `4` or `5`, there is a bit-mapping, operator, or bit-direction bug.

Quick sanity check:

\[
|A\cup B|=|A|+|B|-|A\cap B|=4+4-2=6.
\]

This is the inclusion-exclusion principle for two sets; we will use it again when counting `1` bits.

## 4. NOT and Finite Domains: Avoiding "Excess" Bits

A bitset is not merely an integer: it is an **integer paired with domain semantics**. If `U=\{0,\ldots,m-1\}`, only the **lowest `m` bits** correspond to valid elements.

Define the domain mask:

\[
\mathrm{FULL}=(1\ll m)-1.
\]

Here `1 << m` shifts bit 1 left by `m` places, giving `2^m`. Then:

- Domain complement: `complement = (~a) & FULL`.
- Difference: `difference = a & (~b)`. When `a` holds only valid bits, the result cannot acquire out-of-domain bits; you may write `a & ((~b) & FULL)` for clarity.
- Representation invariant: `mask & ~FULL == 0`, meaning no `1` bit lies outside the domain. For non-negative `mask`, this is simply `mask < 1 << m`.

### 4.1. Why Can Python `~x` Be Negative?

Python `int` has arbitrary width, and bitwise NOT is defined semantically in two's complement with infinite sign bits:

```python
width = 8
full = (1 << width) - 1      # 0b11111111 = 255
a = 0b01001101              # 77

assert ~a == -78             # Not an 8-bit unsigned integer!
assert ((~a) & full) == 0b10110010
```

The complement of `A=\{0,2,3,6\}` in `U=\{0,...,7\}` is `\{1,4,5,7\}`, or `0b10110010`. Taking `~a` without masking to the domain and interpreting it directly as a finite set produces an invalid result.

In `a & ~b`, the `1` bits of `a` automatically bound the result when `a` is valid and non-negative. However, **standalone complement** or expressions treating `~b` as a set must mask with `FULL`.

### 4.2. When Domain Size Is Not Divisible by Word Width

If an `m=10`-bit bitset uses 8-bit words, two words are needed:

```text
Word 0: bits 0..7  -> all 8 bits valid
Word 1: bits 8..9  -> only 2 low bits valid
                      remaining 6 bits are padding
```

For the final word, mask off padding bits on complement, raw load, or to enforce the invariant:

```text
last_word_mask = (1 << (m % word_bits)) - 1
When m % word_bits == 0: the final word is fully used; do not apply a 0 mask.
```

In C/C++, shifting by a count equal to or exceeding primitive type width—e.g., `1ULL << 64` for 64-bit `unsigned long long`—is **undefined behavior** under language shift rules. Handle the exact-multiple case separately or use an all-ones mask.

## 5. Counting Elements: `popcount`

A bitset has one `1` bit per present element. Hence **set cardinality** is the count of `1` bits:

\[
|A|=\operatorname{popcount}(a).
\]

Common names are `popcount`, `population count`, or `Hamming weight`. Modern hardware and libraries typically support fast `1`-bit counting; exact API names vary by language.

From the earlier example:

```text
A       = 01001101    popcount(A)       = 4
B       = 11000110    popcount(B)       = 4
A AND B = 01000100    popcount(A AND B) = 2
A OR B  = 11001111    popcount(A OR B)  = 6
A XOR B = 10001011    popcount(A XOR B) = 4
```

This yields useful formulas:

\[
\begin{aligned}
|A\cap B| &= \operatorname{popcount}(a\mathbin{\&}b),\\
|A\cup B| &= \operatorname{popcount}(a\mathbin{|}b),\\
|A\setminus B| &= \operatorname{popcount}(a\mathbin{\&}\mathord{\sim}b),\\
|A\triangle B| &= \operatorname{popcount}(a\mathbin{\hat{}}b).
\end{aligned}
\]

Two common consistency checks:

\[
|A\cup B|=|A|+|B|-|A\cap B|,
\]

\[
|A\triangle B|=|A|+|B|-2|A\cap B|.
\]

These are **set identities**, holding regardless of storage format. If bitset code has a bug in one expression, these identities help expose it.

### 5.1. Counting `1` Bits in Python and C++

Python 3.10+ provides `int.bit_count()`:

```python
a = 0b01001101
b = 0b11000110

assert a.bit_count() == 4
assert (a & b).bit_count() == 2
assert (a | b).bit_count() == 6
assert (a & ~b).bit_count() == 2
assert (a ^ b).bit_count() == 4
```

C++20 provides `std::popcount` in `<bit>` for supported unsigned integer types; `std::bitset<N>` provides `.count()`. Word-level `popcount` is typically treated as `O(1)` **when the computation model includes a constant-time primitive**; otherwise include the bit-counting loop cost.

Do not assume "`bit_count` is always `O(1)`" for Python integers spanning millions of bits: the number of machine words read grows with representation length.

## 6. Python Code: Set Operations via Bitmasks

The example below wraps basic operations to avoid mapping and difference-order bugs. Elements are integer indices in `0..width-1`:

```python
def encode(elements: set[int], width: int) -> int:
    """Convert an index set into a width-bit bitmask."""
    if width < 0:
        raise ValueError("width must be non-negative")

    mask = 0
    for i in elements:
        if not 0 <= i < width:
            raise ValueError(f"element {i} outside 0..{width-1}")
        mask |= 1 << i
    return mask


def decode(mask: int, width: int) -> set[int]:
    """Read set bits into a set of in-domain indices."""
    if width < 0 or not 0 <= mask < (1 << width):
        raise ValueError("invalid mask or width")
    return {i for i in range(width) if mask & (1 << i)}


width = 8
full = (1 << width) - 1
a = encode({0, 2, 3, 6}, width)  # 0x4D
b = encode({1, 2, 6, 7}, width)  # 0xC6

union = a | b                    # Union
intersection = a & b             # Intersection
difference_ab = a & ~b           # Difference A minus B
difference_ba = b & ~a           # Difference B minus A
symmetric_difference = a ^ b     # Symmetric difference
complement_a = (~a) & full        # Complement of A in U

assert decode(union, width) == {0, 1, 2, 3, 6, 7}
assert decode(intersection, width) == {2, 6}
assert decode(difference_ab, width) == {0, 3}
assert decode(difference_ba, width) == {1, 7}
assert decode(symmetric_difference, width) == {0, 1, 3, 7}
assert decode(complement_a, width) == {1, 4, 5, 7}

assert union.bit_count() == 6
assert intersection.bit_count() == 2
assert union.bit_count() == (
    a.bit_count() + b.bit_count() - intersection.bit_count()
)
```

Here Python `set[int]` serves only for conversion and illustration; `union`, `intersection`, and `difference_ab` are actually **integers used as bitsets**. Over integer sets in a fixed universe, bitwise ops process many elements at once in machine words.

### 6.1. Testing, Adding, Removing, and Toggling a Single Element

Assuming valid position `i` (`0 <= i < width`):

| Need | Formula | Meaning |
| --- | --- | --- |
| Check `i ∈ A` | `bool(a & (1 << i))` | Test bit `i` |
| Add `i` to `A` | `a \|= 1 << i` | Set bit `i` to 1 |
| Remove `i` from `A` | `a &= ~(1 << i)` | Set bit `i` to 0 |
| Flip state of `i` | `a ^= 1 << i` | Toggle bit `i` between 0 and 1 |
| Test empty | `a == 0` | No `1` bits |
| Test `A ⊆ B` | `(a & ~b) == 0` | No element in `A` is absent from `B` |
| Test disjoint | `(a & b) == 0` | No common elements |

Permission-set update example:

```python
READ, WRITE, DELETE, ADMIN = 0, 1, 2, 3
permissions = 0

permissions |= 1 << READ
permissions |= 1 << WRITE
assert permissions == 0b0011
assert permissions & (1 << READ)  # Has read permission
assert not (permissions & (1 << DELETE))

permissions &= ~(1 << WRITE)      # Revoke write permission
assert permissions == 0b0001

permissions ^= 1 << DELETE        # Toggle delete permission on
assert permissions == 0b0101
```

**Note:** XOR is "toggle", not equivalent to "add" when the bit is already 1; calling XOR twice restores the old state. For idempotent addition, use OR.

### 6.2. Algebraic Identities for Self-Testing

For valid bitsets over the same domain:

```text
A | B == B | A                     (union commutativity)
A & B == B & A                     (intersection commutativity)
A | A == A                         (union idempotence)
A & A == A                         (intersection idempotence)
A & (B | C) == (A & B) | (A & C)   (distributivity)
(A & ~B) & B == 0                  (difference disjoint from B)
(A ^ B) == ((A | B) & ~(A & B))    (symmetric difference)
```

Here `A`, `B`, `C` denote **bitmask values**, not Python `set` variables. These identities help write *property-based tests* when building a bitset structure.

## 7. C++: `std::bitset` and Unsigned Integers

When universe size `N` is known at compile time, C++ `std::bitset<N>` provides a fixed-width bit sequence along with bitwise operators and `count()`.

```cpp
#include <bitset>
#include <cassert>
#include <cstddef>

int main() {
    std::bitset<8> a(0b01001101);
    std::bitset<8> b(0b11000110);

    auto uni   = a | b;
    auto inter = a & b;
    auto diff  = a & ~b;
    auto sym   = a ^ b;
    auto comp  = ~a;  // Automatically bounded to the 8 bits of the bitset.

    assert(uni.to_string()   == "11001111");
    assert(inter.to_string() == "01000100");
    assert(diff.to_string()  == "00001001");
    assert(sym.to_string()   == "10001011");
    assert(comp.to_string()  == "10110010");

    assert(uni.count() == 6);
    assert(inter.count() == 2);

    a.set(5);               // Add element 5.
    assert(a.test(5));
    a.reset(5);             // Remove element 5.
    assert(!a.test(5));
    a.flip(5);              // Flip bit 5.
    assert(a.test(5));
}
```

A benefit of `std::bitset<8>` is that `~a` **flips only the 8 bits** of the domain, needing no manual mask unlike Python `int`. However, size `N` must be a compile-time constant; when the domain varies at runtime, use a dynamic representation such as a `uint64_t` word array or dynamic bitset library.

When using fixed-width unsigned integers in C++, avoid:

- Shifting left or right by a negative count or a count **greater than or equal to type width**.
- Assuming `~x` has only `N` bits when `N` is smaller than type width; apply a domain mask whenever needed.
- Shifting signed types where results overflow into undefined or unintended behavior; use unsigned types for integer bitmasks.
- Reading memory byte layout as bit meaning: `bitset.to_string()` prints **high bits on the left**, while element `0` is the least significant bit.

## 8. Multi-Word Bitsets and Complexity

With a domain of `m` elements, one `w`-bit word holds at most `w` membership flags. If `m > w`, we need:

\[
W=\left\lceil \frac{m}{w}\right\rceil
\]

machine words. Element `i` resides at:

```text
word_index = i // w
bit_offset = i % w
bit        = 1 << bit_offset
```

When two bitsets share the same domain, execute operations word by word:

```text
for j in 0 .. W-1:
    union[j]        = a[j] | b[j]
    intersection[j] = a[j] & b[j]
    difference[j]   = a[j] & ~b[j]
    xor[j]          = a[j] ^ b[j]
```

For **complement**, mask off padding bits in the final word whenever `m` is not divisible by `w`. Maintain the zero-padding invariant even after loading raw data from memory or disk.

### 8.1. Time and Space in Terms of `m` and `w`

Assume a RAM/word-RAM model executing `AND`, `OR`, `XOR`, `NOT`, and word access in `O(1)`. For two `m`-bit bitsets:

| Operation | Word operations | Time | Extra space |
| --- | ---: | --- | --- |
| Test/add/remove one element | `O(1)` | `O(1)` | `O(1)` |
| Full union/intersection/difference/symmetric diff | `Θ(W)` | `Θ(⌈m/w⌉)` | `O(W)` for new result; `O(1)` in place |
| Test disjointness | Up to `W` words | `O(W)` worst case; can exit early | `O(1)` |
| Test subset | Up to `W` words | `O(W)` worst case; can exit early | `O(1)` |
| Count all elements | `W` words scanned | `O(W)` when word `popcount` is `O(1)` | `O(1)` besides counter |
| Store one bitset | `W` words | — | `Θ(W)` words, i.e., `Θ(Ww)` word-level bits; meaningful bits are `m` |

When `m <= w`, union/intersection/difference execute in a single word instruction, typically `O(1)`. When `m` is large, never state "intersecting two sets is always `O(1)`" because `W` words must be processed.

Counting all `1` bits proceeds via:

```text
count = 0
for each word in bitset:
    count += popcount(word)
```

Treating `popcount(word)` as a constant-time primitive is a model choice; on environments lacking hardware support, per-word cost reflects the bit-counting algorithm. For very large `m`, the `count` variable also needs enough bits to represent up to `m`.

### 8.2. Comparing with Hash Sets and Element Lists

A **bitset** consumes memory proportional to the **entire universe `m`**, even when few elements are present. Hash sets or element lists consume memory proportional to the actual element count `k`.

| Trait | Bitset over domain `m` | Hash set of `k` elements | Sorted index array of `k` elements |
| --- | --- | --- | --- |
| Memory | `Θ(m)` bits for bit payload + metadata | `O(k)` entries/slots + table overhead | `O(k)` indices; each index needs enough bits |
| Membership test | `O(1)` via word addressing | Expected `O(1)` with good hashing | `O(log k)` via binary search if random-access |
| Intersection of two sets | `O(m/w)` via word-level AND | Usually iterate smaller set and probe larger; depends on sizes & hashing | Merge/intersect two sorted lists in `O(k_A+k_B)` |
| Best suited for | Manageable finite domains; frequent bulk set ops | Huge domains, sparse elements | Ordered iteration needed and relatively static data |

Real-world trade-offs also involve cache behavior and allocation overhead. Bitsets benefit from contiguous storage and vectorized/word ops; hash sets pay bucket/pointer overhead while storing only active items. If a domain spans billions of indices with only dozens of elements, a full-universe bitset is wasteful.

**Density** can be defined as `density = k/m`. When density is high or many unions/intersections are run over the same domain, bitsets are compelling. When density is tiny and the domain is vast, lists or sets make more sense. No single density threshold fits every system.

## 9. Applications: Access Permissions and Graphs

### 9.1. Access Permissions Using One Bit per Permission

Suppose permission universe `U = \{READ, WRITE, DELETE, ADMIN\}` maps to bits `0,1,2,3`:

```text
User A: READ, WRITE             -> 0011
Role B: READ, DELETE, ADMIN     -> 1101

Combined permissions  A | B     -> 1111  (all four)
Common permissions    A & B     -> 0001  (READ)
Only A has            A & ~B    -> 0010  (WRITE)
Count of A's perms              -> popcount(0011) = 2
```

This is the **bitflags** pattern: each permission gets an invariant bit position. It works well for small permission sets with stable encodings across components. When permission rules involve conditions, role hierarchies, explicit deny precedence, or contextual attributes, a plain bitset alone cannot express the entire authorization policy.

### 9.2. Neighbor-Set Intersection in Graphs

In a simple undirected graph with `V` vertices `0..V-1`, store each vertex `v`'s neighbor list as a `V`-bit bitset `adj[v]`. Then:

\[
\text{Common neighbors of }u,v
=\operatorname{popcount}(adj[u]\mathbin{\&}adj[v]).
\]

Example:

```text
V = {0,1,2,3,4,5}
N(1) = {0,2,4,5} -> bitset 110101
N(3) = {2,4,5}   -> bitset 110100
Intersection      -> bitset 110100
Common neighbor count = 3
```

Writing high bits on the left, `N(1)` has bits `5,4,2,0`; `N(3)` has bits `5,4,2`. To count common neighbors of two vertices, AND their bit rows and count `1` bits.

If each row has `V` bits and word width is `w`, one query takes `O(⌈V/w⌉)` word operations (assuming `O(1)` word `popcount`). Storing bit rows for **all `V` vertices** uses `Θ(V²)` bits, whereas adjacency lists typically use `O(V+E)` index units on sparse graphs. Hence frequent common-neighbor queries on dense graphs benefit from bitsets; very sparse graphs generally prefer adjacency lists or compressed representations.

### 9.3. Extensible Operations

Bitwise ops support additional rules without per-element function loops:

- **Disjointness check:** two groups share no elements when `a & b == 0`.
- **Satisfaction check:** permission set `have` covers all `required` permissions when `(required & ~have) == 0`.
- **Difference count:** `popcount(a ^ b)` equals the **Hamming distance** between two equal-width bit sequences.
- **Multi-set union:** start with bitmask 0 and OR each set in turn; final `1` bits are elements appearing at least once.
- **Multi-set intersection:** start with `FULL` (or the first set) and AND each set; final `1` bits are elements present in all sets examined.

Across multiple sets, cost generally scales as **number of bitsets combined × words per bitset**, absent early termination or alternative data structures.

## 10. Common Bugs and Representation Selection Process

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| Reading `0b0101` as elements 1 and 3 | Bit 0 is on the right; 1s are at positions 0 and 2 | Write index headers above bit strings and standardize LSB |
| Using XOR to compute `A ∖ B` | XOR keeps elements belonging only to `B` | Use `a & ~b` |
| Using Python `~a` as finite-domain complement | Python `~a` is negative with infinite sign bits semantically | Use `(~a) & ((1 << m) - 1)` |
| ORing two sets with different ID mappings | The same bit position can mean two different objects | Standardize universe and element → index mapping before combining |
| Forgetting to clear padding bits in last word | `NOT` can invent phantom elements; `popcount` miscounts | Mask valid bits in the final word |
| Using `1 << i` when `i` exceeds C++ integer width | Wrong shift or undefined behavior | Validate range, use unsigned types, and/or multi-word arrays |
| Claiming bitset intersection is always `O(1)` | When `m > w`, must process `ceil(m/w)` words | State `m`, `w`, and instruction model |
| Using bitset on huge domain with very sparse data | Memory scales with universe size, not active items | Consider hash sets, index lists, or compressed bitmaps |
| Confusing `&` with `and`, `\|` with `or` in Python | Logical operators evaluate truthiness and return operands, not bitwise results | Use bitwise operators for bitmasks |
| Confusing complement with difference | `~b` yields everything outside `B`, not restricted to `A` | Distinguish `A ∖ B` (`a & ~b`) from complement (`FULL & ~b`) |

When deciding whether to use a bitset, answer in order:

1. **What is the universe?** Is max element count `m` manageable? Is there a stable ID mapping?
2. **Which operations are needed?** Single-element lookups only, or frequent union, intersection, difference, counting, and subset checks?
3. **Is data sparse or dense?** Does total bit space `m` impose heavy overhead relative to actual elements `k`?
4. **Single-word or multi-word bitset?** Compute `W=ceil(m/w)`; do not blindly treat bulk operations as `O(1)`.
5. **Persistence, files, or network transmission?** Agree on bit order, width, byte order when byte-serializing, and padding-bit rules.
6. **Concurrency needed?** Bit operations on a word are not implicitly atomic across threads; add synchronization or atomic ops where required.

## 11. Practice Exercises

**Exercise 1 — Hand calculation.** With universe `U={0,...,7}`, `A={0,2,3,6}`, and `B={1,2,6,7}`, write the 8-bit binary forms of `A`, `B`, `A∪B`, `A∩B`, `A∖B`, `B∖A`, and `A△B`.

**Exercise 2 — Bit counting.** For the two masks in Exercise 1, compute `popcount(a)`, `popcount(b)`, `popcount(a & b)`, and `popcount(a | b)`. Verify using inclusion-exclusion.

**Exercise 3 — Complement.** With `m=8` and `a=0b01001101`, compute `(~a) & 0xFF`. Explain why `~a` alone in Python does not produce the desired 8-bit unsigned integer.

**Exercise 4 — Subset check.** Given `required = 0b0101` and `have = 0b1101`, which expression tests `required ⊆ have`? If `have` changes to `0b1001`, how does the result change?

**Exercise 5 — Multi-word domain.** A universe has `m=130` elements and `w=64`-bit machine words. How many words store one bitset? How many bits are truly valid in the final word? At most how many words must intersection and `popcount` process?

**Exercise 6 — Representation comparison.** One problem has sets of ~50 codes out of a 10-million-code universe. Another maintains thousands of subsets of a 256-permission universe with frequent unions and intersections. Which problem is a stronger candidate for a direct bitset? Explain via density and memory.

**Exercise 7 — Common neighbors.** A 6-vertex graph has `N(1)={0,2,4,5}` and `N(3)={2,4,5}`. Compute the bitmasks for both neighbor sets, their intersection, and the common neighbor count.

**Exercise 8 — Property testing.** Write at least three identities for two valid same-domain bitsets that verify correctness of union, intersection, difference, XOR, and `popcount`.

<details>
<summary>Answer Hints</summary>

1. `A=01001101`, `B=11000110`, `A∪B=11001111`, `A∩B=01000100`, `A∖B=00001001`, `B∖A=10000010`, and `A△B=10001011`.
2. `popcount(a)=4`, `popcount(b)=4`, `popcount(a&b)=2`, `popcount(a|b)=6`. Check: `4+4-2=6`.
3. `(~a) & 0xFF = 0b10110010`, corresponding to `{1,4,5,7}`. Python `~77=-78` due to arbitrary-width signed NOT semantics; masking with `0xFF` keeps only the low eight bits.
4. Check `(required & ~have) == 0`. With `have=1101`, true: both required bits `0` and `2` are present. With `have=1001`, false because bit `2` is missing.
5. `W=ceil(130/64)=3` words. The final word uses `130-2×64=2` valid bits. Full intersection and popcount scan three words, masking padding properly where required.
6. A 10-million universe with 50 codes per set is extremely sparse: a direct bitset uses ~1.25 MB per set before metadata, so a sparse structure is far more efficient. A 256-permission universe takes only 256 bits (32 bytes) per set, making frequent union/intersection ideal for bitsets.
7. `N(1)=110101`, `N(3)=110100`; intersection `110100` has three `1` bits, i.e., three common neighbors `{2,4,5}`.
8. Examples: `a|b == b|a`; `a&b == b&a`; `(a&~b)&b == 0`; `popcount(a|b) == popcount(a)+popcount(b)-popcount(a&b)`; `a^b == (a|b)&~(a&b)`.

</details>

## 12. Takeaways

**A subset of a finite universe can be represented with one bit per element.** Under that mapping: **union = OR**, **intersection = AND**, **difference `A∖B` = AND with NOT `B`**, **symmetric difference = XOR**, and **cardinality = popcount**. These rules follow directly from bit `i` being 1 if and only if element `i` is present.

In practice, three conditions govern correctness and efficiency: **the element-to-bit-position mapping must be consistent; NOT must be bounded to the valid domain; and multi-word bitset costs scale with `ceil(m/w)`**. Bitsets shine when the domain is small or dense and bulk set operations are frequent; for vast domains with sparse elements, compare memory and time against hash sets, index lists, or compressed representations.
