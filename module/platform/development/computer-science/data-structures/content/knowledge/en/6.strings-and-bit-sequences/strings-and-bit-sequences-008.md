# Bit Sequences and Packing Multiple Booleans into a Machine Word

## 1. Why Pack Boolean Values?

Suppose a system tracks **one million on/off states**: visited vertices in a graph, permissions granted to users, completed lessons, or whether sensors are active. Each state needs only **one bit of information**: `0` (false/off) or `1` (true/on).

If each state occupies a one-byte slot, one million states take about **1,000,000 bytes** for data alone. Packing eight states into each byte cuts data to **125,000 bytes**. On a 64-bit machine, we can manipulate **64 booleans residing in a single machine word** with bitwise instructions.

In the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, the aim of this topic is to understand how a **data representation** changes memory efficiency and operation speed. This connects to arrays, stacks, queues, hash tables, trees, heaps, and especially graph algorithms needing `visited` state tracking. Selecting a structure must satisfy invariants and access patterns while balancing time, memory, and implementation complexity.

**After this lesson, you will be able to:**

1. Interpret a *bit sequence / bit vector* and a *machine word*.
2. Use *bitmasks* to read, set, clear, and toggle individual booleans.
3. Map an index of a long bit sequence to a **word index** and a **bit offset within the word**.
4. Calculate memory, complexity, and edge conditions when length is not divisible by word width.
5. Decide when a bitset is appropriate versus a boolean array, hash set, or sparse representation.

## 2. Data Model: From One Boolean to a Bit Sequence

### 2.1. Bits and Machine Words

A bit takes value `0` or `1`. A **machine word** is a group of bits a processor handles naturally in single integer or bitwise operations. We typically consider word width `w = 32` or `w = 64` bits; `w` must be determined from the data type and execution environment, never assumed uniform across all machines.

Example **8-bit** word for easy inspection:

```text
Bit position:  7  6  5  4  3  2  1  0
Value:         0  0  1  0  1  0  0  0
              └─────── 00101000 ────┘

Bits set: positions 3 and 5.
Unsigned integer value: 2^3 + 2^5 = 8 + 32 = 40.
```

In this lesson, we adopt the convention that **bit 0 is the least significant bit** (LSB) with weight `2^0`; bit `k` has weight `2^k`. Given an unsigned word `x`, the boolean at position `k` is extracted via:

\[
\operatorname{get}(x,k)=(x\gg k)\ \&\ 1
\]

Here `>>` is right shift and `&` is bitwise AND. In Python, C, C++, and many other languages, these operators are likewise written `>>` and `&`.

**Ordering note:** binary notation writes higher-order bits on the **left** and bit 0 on the **right**. This is numerical value notation; byte ordering in memory (*endianness*) is a separate serialization concern.

### 2.2. Bit Sequences Longer Than One Word

Suppose we store `n` booleans in unsigned words, each `w` bits wide. The required word count is:

\[
m=\left\lceil\frac{n}{w}\right\rceil
\]

For a boolean at **logical index** `i` (0-based):

\[
\operatorname{wordIndex}(i)=\left\lfloor\frac{i}{w}\right\rfloor,\qquad
\operatorname{bitIndex}(i)=i\bmod w
\]

For example, with `n = 130` and `w = 64`, we need `m = 3` words:

| Logical index | Word containing bit | Bit position in word |
| --- | --- | --- |
| `0` | `0` | `0` |
| `63` | `0` | `63` |
| `64` | `1` | `0` |
| `127` | `1` | `63` |
| `128` | `2` | `0` |
| `129` | `2` | `1` |

The first two words have all 64 bits valid. The final word has only **two valid bits**; the remaining 62 bits are **padding bits**. Padding bits must be excluded from counting or normalized to `0` to avoid creating "phantom elements" beyond logical length.

A bit sequence specification includes at least **logical length `n`** and the **index-to-word mapping convention**. Knowing there are three 64-bit words alone cannot distinguish lengths 129, 130, and 192.

## 3. Four Basic Operations with Bitmasks

For a word `x` and valid position `k`, define:

\[
\operatorname{mask}=1\ll k
\]

`mask` has only a single `1` bit at position `k`. Operations:

| Goal | Expression | Explanation |
| --- | --- | --- |
| Read bit `k` | `(x >> k) & 1` | Shift target bit down to lowest position |
| Test whether bit `k` is set | `(x & mask) != 0` | Isolate target bit to check non-zero |
| Set bit `k` to `1` | `x \|= mask` | OR preserves other bits, turns target bit on |
| Clear bit `k` to `0` | `x &= ~mask` | AND with inverted mask clears target bit |
| Toggle bit `k` | `x ^= mask` | XOR flips `0 → 1` or `1 → 0` |

In the table, `|` is bitwise OR, `^` is XOR, and `~` is bitwise NOT. Setting and clearing are **idempotent**: setting an already-`1` bit leaves the value unchanged; clearing an already-`0` bit does likewise. Toggling is **not idempotent**: toggling twice restores the original value.

### 3.1. Step-by-Step Illustration

```text
Initial:             00101000   (40; bits 3 and 5 set)
Set bit 1:           00101010   (42)
Clear bit 5:         00001010   (10)
Toggle bit 3:        00000010   (2)
```

Python example:

```python
x = 0b00101000
print((x >> 3) & 1)      # 1
print((x >> 2) & 1)      # 0

x |= 1 << 1             # Set bit 1
print(f"{x:08b}")       # 00101010

x &= ~(1 << 5)          # Clear bit 5
print(f"{x:08b}")       # 00001010

x ^= 1 << 3             # Toggle bit 3
print(f"{x:08b}")       # 00000010
```

### 3.2. Writing a Bit from a Boolean Value

Given `enabled` (true/false), we commonly write:

```python
def write_bit(word, index, enabled):
    if index < 0:
        raise IndexError("Invalid bit position")
    mask = 1 << index
    if enabled:
        return word | mask
    return word & ~mask

flags = 0
flags = write_bit(flags, 2, True)
flags = write_bit(flags, 5, True)
flags = write_bit(flags, 2, False)
print(flags)               # 32: only bit 5 remains set
```

This code operates on **Python's arbitrary-precision non-negative integers**, imposing no 64-bit limit. With fixed-width words in C/C++ or bitset libraries, ensure `0 <= index < w` before shifting.

## 4. Practical Example: Packing Permission Flags

An application has permissions `READ`, `WRITE`, `DELETE`, `EXPORT`. Instead of four separate boolean fields, each permission can map to a bit:

| Permission | Bit position | Mask |
| --- | --- | --- |
| READ | `0` | `0b0001` |
| WRITE | `1` | `0b0010` |
| DELETE | `2` | `0b0100` |
| EXPORT | `3` | `0b1000` |

```python
READ   = 1 << 0
WRITE  = 1 << 1
DELETE = 1 << 2
EXPORT = 1 << 3

permissions = READ | EXPORT
print(f"{permissions:04b}")       # 1001

can_read = (permissions & READ) != 0
can_write = (permissions & WRITE) != 0
print(can_read, can_write)        # True False

permissions |= WRITE             # Grant WRITE
permissions &= ~EXPORT           # Revoke EXPORT
print(f"{permissions:04b}")       # 0011

required = READ | WRITE
has_all_required = (permissions & required) == required
print(has_all_required)           # True
```

**Check whether all flags are present** via `(permissions & required) == required`; **check whether at least one flag is present** via `(permissions & required) != 0`. These two differ whenever `required` has multiple bits set. When `required = 0`, "has all flags" is vacuously true, whereas "has at least one flag" is false.

This representation fits when **permissions are few, indices are fixed, and permissions are independent**. When permissions involve conditional rules, role hierarchies, or contextual evaluation, a bitmask is only part of the data; business logic is still required.

## 5. Limits in C: Use Unsigned Types and Validate Shift Positions

In C, `uint64_t` (when supported by the platform) is an **exact-width 64-bit** unsigned integer. To build masks, use a 64-bit literal like `UINT64_C(1)` or cast `(uint64_t)1`; avoid shifting an `int` `1` into high bits.

```c
#include <stdbool.h>
#include <stdint.h>

bool read_bit64(uint64_t word, unsigned bit) {
    if (bit >= 64) return false;  // API convention: out-of-range returns false
    return ((word >> bit) & UINT64_C(1)) != 0;
}

bool write_bit64(uint64_t *word, unsigned bit, bool enabled) {
    if (word == 0 || bit >= 64) return false;
    const uint64_t mask = UINT64_C(1) << bit;

    if (enabled) {
        *word |= mask;
    } else {
        *word &= ~mask;
    }
    return true;
}

int main(void) {
    uint64_t flags = 0;
    write_bit64(&flags, 3, true);
    write_bit64(&flags, 63, true);
    write_bit64(&flags, 3, false);
    return read_bit64(flags, 63) ? 0 : 1;
}
```

**Mandatory precautions:**

- Shifting left or right by a count **greater than or equal to the type's bit width** is undefined behavior in C/C++; thus `1ULL << 64` is **invalid** if `unsigned long long` is 64 bits wide.
- Use **unsigned types** to avoid signed shift pitfalls and sign-bit issues; never assume `int` is 64 bits.
- For sequences longer than 64 bits, compute the **word containing the bit** and shift within `0..63`; you cannot reach bit 95 by shifting a single 64-bit word.
- Returning `false` on out-of-bounds in the C read function above is an **illustrative API convention**; production code may require explicit error signaling so "out of bounds" is not confused with "bit is 0."

## 6. Implementing a Multi-Word Bitset

A **bitset** is a collection of boolean states mapped to bit positions. When more than one word is needed, store words in an indexable array:

```text
n = 130, w = 64

words[0]: logical bits   0 .. 63
words[1]: logical bits  64 .. 127
words[2]: logical bits 128 .. 129, followed by padding bits
```

For index `i`:

```python
word_index, bit_index = divmod(i, 64)
mask = 1 << bit_index
```

### 6.1. Python BitSet Class Example

The class below illustrates **logical 64-bit word** organization. Python uses arbitrary-width `int` objects, so this is an **algorithmic model**, not a maximum-RAM-efficiency benchmark like a contiguous `uint64_t` array.

```python
class BitSet:
    WORD_BITS = 64

    def __init__(self, length):
        if length < 0:
            raise ValueError("length cannot be negative")
        self.length = length
        word_count = (length + self.WORD_BITS - 1) // self.WORD_BITS
        self.words = [0] * word_count

    def _position(self, index):
        if not 0 <= index < self.length:
            raise IndexError("Invalid bit index")
        return divmod(index, self.WORD_BITS)

    def get(self, index):
        word_index, bit_index = self._position(index)
        return bool(self.words[word_index] & (1 << bit_index))

    def set(self, index, enabled=True):
        word_index, bit_index = self._position(index)
        mask = 1 << bit_index
        if enabled:
            self.words[word_index] |= mask
        else:
            self.words[word_index] &= ~mask

    def toggle(self, index):
        word_index, bit_index = self._position(index)
        self.words[word_index] ^= 1 << bit_index

    def count(self):
        return sum(word.bit_count() for word in self.words)

    def indices(self):
        for word_index, original_word in enumerate(self.words):
            word = original_word
            while word:
                low_bit = word & -word
                bit_index = low_bit.bit_length() - 1
                yield word_index * self.WORD_BITS + bit_index
                word ^= low_bit

visited = BitSet(130)
visited.set(0)
visited.set(64)
visited.set(129)
print(visited.get(64))       # True
print(visited.get(65))       # False
print(visited.count())       # 3
print(list(visited.indices()))  # [0, 64, 129]

visited.toggle(64)
print(list(visited.indices()))  # [0, 129]
```

Here every padding bit starts at `0` and `set`/`toggle` only accept `index < length`, so padding bits never turn on. For **word-wide** operations such as NOT, handle padding bits explicitly to preserve the invariant.

### 6.2. Handling Padding Bits After NOT

If NOT flips all 64 bits of each word, the final word may acquire `1` bits beyond logical length. For example, with `n = 130`, the final word has only two valid bits.

```python
WORD_BITS = 64
WORD_MASK = (1 << WORD_BITS) - 1

def invert_words(words, length):
    expected = (length + WORD_BITS - 1) // WORD_BITS
    if length < 0 or len(words) != expected:
        raise ValueError("Bitset length mismatch")

    result = [(~word) & WORD_MASK for word in words]

    # Mask off padding bits in the final word if length is not a multiple of 64.
    tail_bits = length % WORD_BITS
    if result and tail_bits:
        result[-1] &= (1 << tail_bits) - 1
    return result

print(invert_words([0, 0, 0], 130))
# [18446744073709551615, 18446744073709551615, 3]
```

To create a mask of `r` valid low bits in a word, use `(1 << r) - 1` for `0 <= r <= w` when the language supports wide enough integers. **In C/C++ on a `w`-bit word, avoid shifting `1 << w`**; when `r = w`, use an all-ones constant (such as `UINT64_MAX`) instead of shifting by the full width.

## 7. Set Operations on Bit Sequences

If each index `i` represents an element of a **fixed universe** `U = {0, 1, ..., n - 1}`, a bitset represents a subset of `U`: bit `1` means the element is in the set.

Assuming two bitsets `A` and `B` share the **same length and index-mapping convention**:

| Set operation | Bitwise operation | Meaning |
| --- | --- | --- |
| Intersection `A ∩ B` | `A & B` | Positions set in both |
| Union `A ∪ B` | `A \| B` | Positions set in at least one |
| Difference `A \ B` | `A & ~B` | Positions set in A and clear in B |
| Symmetric difference `A △ B` | `A ^ B` | Positions set in exactly one |
| Complement in `U` | `~A` with `n`-bit mask | All valid positions not in A |

8-bit word example:

```python
A = 0b00101100
B = 0b00011010
MASK = 0xFF

print(f"{A & B:08b}")            # 00001000
print(f"{A | B:08b}")            # 00111110
print(f"{A & ~B:08b}")           # 00100100
print(f"{A ^ B:08b}")            # 00110110
print(f"{(~A) & MASK:08b}")      # 11010011
```

In Python, `~A` on a non-negative integer yields a **negative integer** under semantically infinite-width two's complement. Hence, for the complement of an **`n`-bit sequence**, apply a domain mask such as `(~A) & ((1 << n) - 1)`. In multi-word arrays, mask off padding bits in the final word after NOT.

### 7.1. Subset and Disjointness Checks

- `A` is a subset of `B` when `(A & B) == A`, assuming out-of-domain bits are handled properly.
- Two sets are disjoint when `(A & B) == 0`.
- A set is empty when no bits are set.

With multiple words, apply AND/OR/XOR across **corresponding word indices**. With `m = ceil(n/w)` words, scanning all words takes `O(m)` word operations, or `O(ceil(n/w))`.

### 7.2. Counting Set Bits: Population Count

The number of `True` elements is the number of `1` bits (*popcount* or *population count*).

```python
mask = 0b10110100
print(mask.bit_count())      # 4
```

On a fixed-width word, many CPUs provide a dedicated instruction making this very fast. An `n`-bit sequence must count across its words, typically **`O(ceil(n/w))` word operations**. In Python, `int.bit_count()` iterates over internal digits of the integer; for very large integers, do not treat its cost as `O(1)`.

### 7.3. Iterating Over Set Positions

A useful technique when few bits are set is repeatedly isolating the lowest set bit:

```python
mask = 0b10100100   # Positions 2, 5, 7 set
positions = []

while mask:
    lowest = mask & -mask
    position = lowest.bit_length() - 1
    positions.append(position)
    mask &= mask - 1

print(positions)      # [2, 5, 7]
```

The identity `mask & (mask - 1)` clears the lowest `1` bit; `mask & -mask` isolates that bit. In a `w`-bit word model, the loop runs for the **number of set bits** rather than every position in the word. For very large Python integers, each operation's cost still depends on the number of internal machine digits.

## 8. Memory and Complexity Estimates

If a boolean array stores each element in **one byte**, data alone takes `n` bytes. An ideal packed bit sequence takes:

\[
M_{\text{packed}}=\left\lceil\frac{n}{8}\right\rceil\ \text{bytes}
\]

If stored in `w`-bit machine words with `w` divisible by 8, word storage takes:

\[
M_{\text{words}}=
\left\lceil\frac{n}{w}\right\rceil \times \frac{w}{8}
\quad \text{bytes}
\]

| State count `n` | 1 byte per state | Packed in 64-bit words | Model savings |
| --- | ---: | ---: | ---: |
| `5` | 5 bytes | 8 bytes (1 word) | None due to rounding up to 1 word |
| `64` | 64 bytes | 8 bytes (1 word) | 56 bytes |
| `130` | 130 bytes | 24 bytes (3 words) | 106 bytes |
| `1,000,000` | 1,000,000 bytes | 125,000 bytes (15,625 words) | 875,000 bytes |

**These are data-region byte counts in the model**, not total process memory. A `bool` array may use a different representation depending on the language, and a bitset adds metadata such as length, pointer, spare capacity, or allocator headers. For example, in Python `list[bool]` holds references to objects and `list[int]` simulating words still incurs substantial overhead; measure real RAM with actual data types and profiling tools.

### Operation Costs: In Terms of Machine Words

Let `m = ceil(n/w)` for fixed word width `w`:

| Operation | Single `w`-bit word | `n`-bit sequence in `m` words |
| --- | --- | --- |
| Read, set, clear, toggle at valid index | `O(1)` | `O(1)` to locate and update one word |
| Count all set bits | `O(1)` in model with hardware word popcount | `O(m)` |
| AND/OR/XOR two sequences | `O(1)` | `O(m)` |
| Clear all to 0 | `O(1)` | `O(m)` |
| Iterate all `n` states | `O(w)` if checking every bit | `O(n)` |
| Find first set bit | Can use word bit-scan instruction | Worst-case scan `O(m)` words |
| Insert or delete at logical position shifting trailing bits | Can shift within word | Typically `O(m)` to shift and carry bits across word boundaries |

`O(1)` bounds on a **fixed word** assume machine-word operations are constant-time. With Python's arbitrary-width `int`, setting a very high bit or ORing/NOTing huge integers traverses/allocates proportional to **internal machine digits**; never assume every bitwise op on Python `int` is constant-time.

## 9. Comparing Bitsets with Alternatives

| Criterion | Boolean array | Packed bitset | Index set (`set`/hash table) |
| --- | --- | --- | --- |
| Data payload | Typically 1 slot/boolean; actual bytes vary | ~1 bit/boolean plus padding | Stores only active indices |
| Indexed access | Usually `O(1)` | `O(1)` for fixed words | Expected `O(1)` membership by key |
| Read/modify one item | Clear, usually direct | Needs mask and bit convention | Uses insert/remove operations |
| Union/intersection of large sets | Usually iterates elements | Processes `w` states per word | Iterates stored items; speed depends on set size |
| Huge index universe with very few set bits | Memory scales with universe size | Still scales with universe size | Often more suitable |
| Positional insert/delete shifting subsequent indices | Must shift elements | Must shift bits across words | Not an index-ordered linear representation |
| Code clarity | High | Requires bitwise and word-boundary care | High when used as a set |

When the **index domain is dense and stable**, e.g., states for 100,000 vertices numbered from `0`, a bitset is a strong candidate. If only a few IDs are active out of billions of possible IDs, a bitset wastes vast empty space and a `set` or compressed bitmap is likely better.

**Compressed bitmaps** reduce memory when `0`/`1` bits form favorable patterns, at the cost of more complex decoding and manipulation algorithms. No single option fits every data density and query mix.

## 10. Application: Visited Set in Graph Traversal

In BFS/DFS, we must track **whether each vertex has been visited**. With `V` sequentially numbered vertices, `visited` can be stored as:

- A boolean array of length `V`: simple and convenient.
- A bitset of length `V`: saves data memory when `V` is large.
- A hash table/index set: suitable when the ID space is huge yet few vertices are actually visited.

Example using a single Python integer as a bitmask for a small graph:

```python
from collections import deque

# Graph with 5 vertices, labeled 0..4.
adj = [
    [1, 2],     # 0
    [3],        # 1
    [3, 4],     # 2
    [],         # 3
    [0],        # 4
]

def bfs_bitmask(adj, start):
    if not 0 <= start < len(adj):
        raise IndexError("Invalid start vertex")

    visited = 1 << start
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in adj[u]:
            if (visited & (1 << v)) == 0:
                visited |= 1 << v
                queue.append(v)
    return order

print(bfs_bitmask(adj, 0))   # [0, 1, 2, 3, 4]
```

**BFS invariant:** mark vertex `v` as soon as it is enqueued so a vertex with multiple incoming edges is not enqueued repeatedly. This example assumes every neighbor label `v` in adjacency lists is a valid non-negative vertex index.

Adjacency-list BFS visits at most `V` vertices and `E` edges, taking `O(V+E)` time when bit tests/sets are `O(1)` on fixed words or a direct-word bitset. **The version using one large Python integer** has bitwise cost scaling with integer magnitude, so do not blindly apply the exact same time bound for arbitrary `V`. The queue can still require `O(V)` auxiliary space, so compressing `visited` does not reduce total BFS memory to `O(V/8)` bytes.

## 11. Distinguishing Bit Sequences from `'0'` and `'1'` Character Strings

For example, display data `"10110001"` is an **eight-character text string**, whereas `0b10110001` is a **numeric value whose binary representation has eight significant bits**. You cannot take text string length as packed bit length in RAM.

```python
text = "10110001"
packed = int(text, 2)
print(len(text))               # 8 characters
print(packed)                  # 177
print(packed.to_bytes(1, "big"))  # b'\xb1'
```

A string of eight ASCII `'0'`/`'1'` characters occupies eight ASCII-encoded bytes (excluding string object overhead), whereas a single byte can encode all eight states. Unicode encoding and runtime string storage carry their own rules and costs.

### 11.1. Sending/Receiving Bitsets as Bytes

When writing a bitset to disk or sending it over a network, specify clearly:

1. **Logical length `n`**: to know how many trailing bits are meaningful.
2. **Bit position within each byte/word**: e.g., bit 0 corresponds to the least significant bit.
3. **Byte order** in serialized data: little-endian or big-endian.
4. **Padding bit rule**: typically requiring bits beyond logical length to be 0.

Python example serializing a 16-bit word:

```python
word = 0x1234
print(word.to_bytes(2, "little").hex())  # 3412
print(word.to_bytes(2, "big").hex())     # 1234
```

**Byte order** describes how bytes of a multi-byte value are arranged; it does not alter the convention that **bit `k` has weight `2^k`** within the numeric value. Both sides must agree on both byte layout and boolean-to-logical-index mapping to exchange bitsets accurately.

## 12. Common Mistakes

### Mistake 1 — Shifting Beyond Type Width or Using Signed Types Incorrectly

`1 << 63` may behave unexpectedly if `1` is a 32-bit signed `int`. Use `UINT64_C(1) << bit` and only for `bit < 64`. Shifting a 64-bit type by 64 bits is undefined in C/C++.

### Mistake 2 — Confusing Logical Index with In-Word Offset

For `i = 70`, `w = 64`, the containing word is `1` and the in-word offset is `6`. Shifting `words[1]` directly by `1 << 70` is wrong; use `1 << 6` with the right type.

### Mistake 3 — Forgetting Padding Bits in the Final Word

When `n` is not divisible by `w`, NOT or loading bytes from disk can turn padding bits to `1`. Counting or iterating those bits yields elements beyond `n`. Keep them at `0` or always mask operations to the valid domain.

### Mistake 4 — Confusing Python `~mask` with a Finite Bitmask

`~0` in Python is `-1`, not a byte `0b11111111`. Mask with `& ((1 << n) - 1)` when computing a finite `n`-bit complement.

### Mistake 5 — Using OR When XOR Is Needed, or Vice Versa

`OR` **sets a bit on**, whereas `XOR` **toggles state**. Calling `x ^= mask` twice returns the bit to its old value; using XOR instead of OR can accidentally clear an already-set flag.

### Mistake 6 — Assuming Concurrent Bit Updates Are Always Safe

If multiple threads update different bits in **the same shared word**, read-modify-write operations like `word |= mask` can lose updates without synchronization. When concurrency is involved, use appropriate atomic primitives, locks, or partitioned write ownership by design. Distinct logical bits do not make updates to the same machine word independent in hardware.

### Mistake 7 — Confusing Single-Word Complexity with Arbitrary-Width Integers

OR on a 64-bit word can be treated as `O(1)`. OR on a multi-million-bit Python integer processes many internal digits and may allocate a new integer, scaling with representation length.

## 13. Decision Process for Storing Boolean States

1. **Identify the index domain:** are there `n` positions `0..n-1` or sparse, non-contiguous IDs? If sparse, consider remapping to dense indices or using a set.
2. **Measure set-bit density:** mostly `0`, mostly `1`, or constantly changing? Dense sequences suit bitsets; ultra-sparse data suits other representations.
3. **Identify dominant operations:** read/write single bits, popcount, union/intersection, or inserting positions that shift subsequent indices?
4. **Choose word width and data type:** `uint32_t`, `uint64_t`, dedicated bit arrays, or bitset libraries; watch language memory management and integer widths.
5. **State clear invariants:** `0 <= i < n`, `m = ceil(n/w)`, padding bits excluded from data, binary ops require identical domains.
6. **Verify correctness:** test indices `0`, `w-1`, `w`, `n-1`, `n`, empty sequence, lengths not divisible by word size, and NOT on the final word.
7. **Evaluate real performance:** include metadata, allocation cost, multi-word scans, synchronization, and interaction with queues/stacks in algorithms.

## 14. Self-Check Exercises

1. An 8-bit word has value `0b01010010`. Which bit positions are set under the LSB = bit 0 convention? After setting bit 0 and clearing bit 4, what binary value remains?
2. We need to store `n = 1,003` booleans in 64-bit words. How many words are needed? How many padding bits are in the final word? Which word and bit offset hold logical index `1,002`?
3. Write a function `is_set(words, n, i)` checking a bit in a 64-bit-word packed sequence, raising an error when the index is negative or not less than `n`.
4. Given two sets in an 8-element universe: `A = {0, 2, 5}` and `B = {2, 3}`. Write their masks and compute intersection, union, and difference `A \ B` using bitwise operators.
5. Why can't you write `1ULL << 64` to construct bit 64 of a 64-bit word in C/C++? How do you access logical index 64 in a 64-bit word array?
6. A 130-bit bitset spans three 64-bit words. If you apply NOT to all three words without masking padding bits, how does `count()` break?
7. In BFS over one million vertices, does replacing a boolean array with a bitset reduce **total** BFS RAM by eightfold? Explain using the other data structures stored.
8. A service has an ID space up to one billion yet only about 10,000 IDs are active. Should you start by testing an uncompressed bitset, a hash set, or a compressed bitmap? State criteria for time, memory, and implementation complexity.

### Hints to Check Selected Answers

- **Question 1:** set bits are `1, 4, 6`; setting bit 0 yields `01010011`, clearing bit 4 leaves `01000011`.
- **Question 2:** `ceil(1003 / 64) = 16` words; `1,024` total positions leave `21` padding bits; `i = 1002` lies in word `15`, offset `42` because `1002 = 15 × 64 + 42`.
- **Question 4:** `A = 0b00100101`, `B = 0b00001100`; intersection `0b00000100`, union `0b00101101`, difference `A \ B = 0b00100001`.

## 15. Takeaways

**Bit sequences** represent many boolean values using single bits instead of separate slots. With `w`-bit words, logical position `i` lives at `words[i // w]` and bit `i % w`; `AND`, `OR`, `XOR`, and `NOT` enable efficient manipulation across whole words or flag groups. Enforce index bounds, control **padding bits**, distinguish fixed-width integers from arbitrary-width integers, and agree on serialization conventions. Bitsets work best for **dense, stable index domains and bulk set operations**; if the domain is ultra-sparse or indices must shift continuously, consider other structures aligned with your invariants and real costs.
