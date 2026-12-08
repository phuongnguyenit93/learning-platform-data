# Finite Key Universe and Machine Word Size

When keys are integers and the range of key values is bounded, we can exploit that very bound to choose a data structure. If all keys lie within a small range, a direct-address array can store values at the position corresponding to each key. If we only need to know whether a key has appeared, a bitset can represent the state of many keys using very little memory.

However, we must distinguish **the number of stored elements** from **the size of the key universe**. A set of 100 keys scattered between 0 and one billion has a small element count but a huge addressing universe; allocating one slot for every possible key would be wasteful. Conversely, if the universe only has a few thousand values, direct addressing or a bitset can be simpler and faster than a hash table.

Machine word size (*machine word size*) also affects how integers are represented and manipulated. A w-bit word can represent \(2^w\) bit patterns; unsigned and signed integers interpret those patterns differently. Addition, bit shifting, masking, and index calculation all need to respect data type widths to avoid overflow or invalid memory access.

This lesson belongs to the **Integer Keys** chapter of the data structures course. We will define finite key universes, build direct addressing and bitsets, understand machine word widths along with integer representation ranges, analyze memory costs, and recognize when to switch to hash tables, search trees, or coordinate compression.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the set of valid keys, the number of elements n, and the key universe size U.
- Calculate the number of positions required for a contiguous integer universe.
- Map keys in [L,H] to array indices by subtracting an offset.
- Explain direct addressing and bitsets.
- Compare O(U), O(U/w), and O(n) memory usage.
- Interpret the value ranges of signed and unsigned w-bit integers.
- Explain integer overflow, modulo arithmetic, and risks when computing universe lengths or offsets.
- Use masks, shifts, and bit operations safely according to word width.
- Choose structures suited for dense, sparse, or unknown key universes.
- Recognize when coordinate compression or another data structure is needed.

## 1. What Is a Finite Key Universe?

A **key universe** is the set of all key values permitted by the problem. Let U denote the number of valid values in the universe, and n denote the actual number of elements currently stored.

If keys are integers in the closed interval:

\[
L\le key\le H,
\]

then the number of possible values is:

\[
U=H-L+1.
\]

For example, keys from −20 to 35 have:

\[
U=35-(-20)+1=56
\]

distinct values. If only 8 keys are currently in use, we have n=8 while U=56.

### Do Not Confuse n with U

| Quantity | Meaning | Example |
|---|---|---:|
| n | Number of keys currently stored | 8 |
| L | Smallest permitted key | −20 |
| H | Largest permitted key | 35 |
| U | Number of possible keys | 56 |

When choosing a structure, U usually determines the cost of direct addressing; n usually determines the cost of a hash table or balanced tree.

### Contiguous and Discrete Universes

A key universe can be:

- **Contiguous:** every integer from L to H is valid.
- **Discrete:** only specific values are valid, e.g., {2, 7, 100, 9000}.
- **Type-bounded:** a key can be any value of a fixed-width integer type, e.g., uint16.

With a discrete universe, the number of valid values may be much smaller than the gap between the minimum and maximum values. If the only keys are {2, 7, 100, 9000}, the universe size is 4, but the span from 2 to 9000 is 8999. Addressing across the span creates many unused slots; a lookup mapping or coordinate compression can map these four keys to indices 0..3.

## 2. Direct Addressing: Using the Key as an Index

If the key universe is contiguous and small enough, we can create an array of U slots. Each key maps to exactly one position:

\[
index(key)=key-L.
\]

For keys from L to H, the index lies in [0,U−1].

Example with L=−20, H=35:

| key | index = key − L |
|---:|---:|
| −20 | 0 |
| −19 | 1 |
| 0 | 20 |
| 7 | 27 |
| 35 | 55 |

The array has 56 positions; key −20 sits at slot 0 and key 35 sits at slot 55.

~~~text
Key universe: -20  -19  ...  -1   0   1   ...  34  35
Index:          0    1  ...  19  20  21   ...  54  55
                |    |         |   |         |    |
                +----+---------+---+---------+----+
                           U-slot array
~~~

### Basic Operations

Assuming each slot stores a value or a "present" marker:

- Search key: inspect slot `key - L`.
- Insert key: write to that slot.
- Delete key: reset the slot to empty.
- Update value: overwrite the corresponding slot.

Provided we verify that the key lies within the universe before accessing the array, each operation is O(1) worst-case.

### Mapping Example

If L=100 and key=103, the index is 3. No sequential search or hash computation is needed to locate the position. The key's location is directly determined by the key value itself.

### Preconditions to Check

Before computing the index and accessing the array, ensure:

\[
L\le key\le H.
\]

If key is outside the universe, `key - L` may be negative or exceed the number of slots. In bounds-checked languages, the operation may raise an error; in C/C++, out-of-bounds array access can lead to undefined behavior.

Do not rely on an index "looking plausible." Bounds checking is part of the data contract.

## 3. Universe Size and Memory Cost

Direct addressing allocates U slots even when only n keys are currently present. If each slot takes b bytes, the array memory is approximately:

\[
Memory\approx U\cdot b.
\]

The cost does not depend directly on n. Therefore, direct addressing is attractive when U is moderate and most of the universe is likely to be used; it is poorly suited when U is huge while n is small.

Examples:

| n | U | Notes |
|---:|---:|---|
| 8,000 | 10,000 | A direct array can be reasonable |
| 8,000 | 1,000,000,000 | A direct array is very wasteful |
| 100 | 1,000 | A direct array is simple |
| 1,000,000 | 1,000,000 | Dense universe; direct addressing can be effective |

This is only a qualitative comparison; the final decision also depends on slot size, hash table overhead, ordering requirements, and actual available memory.

### Direct-Address Map vs. Direct-Address Set

- **Set:** each slot stores a bit or a presence/absence state.
- **Map:** each slot stores a value associated with the key; a sentinel or auxiliary array is needed to distinguish an absent key from a valid value like 0 or `None`.

If only membership is needed, storing one bit per key is usually much more economical than one pointer or one object per slot.

## 4. Bitset: Multiple Keys in One Bit Word

A **bitset** (bitmap) represents the state of U keys using U bits. Each bit corresponds to one key:

- 0: key is absent.
- 1: key is present.

For keys in [L,H], the offset is:

\[
offset=key-L.
\]

If a machine word has w bits, the bit position splits into:

\[
wordIndex=\left\lfloor\frac{offset}{w}\right\rfloor,\qquad
bitIndex=offset\bmod w.
\]

The bitset requires:

\[
\left\lceil\frac{U}{w}\right\rceil
\]

machine words, which is approximately U bits. If w=64 and U=1,000,000, the number of words is 15,625; raw bit storage is about 125,000 bytes, nearly 122.1 KiB.

### Setting, Testing, and Clearing a Bit

With bitIndex=b:

- Set: `word |= (1 << b)`.
- Test: `word & (1 << b)`.
- Clear: `word &= ~(1 << b)`.

Bitwise OR sets the bit to 1; AND with an inverted mask clears the bit to 0; AND tests whether the bit is set.

~~~text
8-bit word (illustration):

bitIndex: 7 6 5 4 3 2 1 0
word:     0 1 0 0 1 0 0 1
mask b=3: 0 0 0 0 1 0 0 0
AND:      0 0 0 0 1 0 0 0

Bit 3 is set.
~~~

### Complexity

For a fixed-size bitset:

- Check a key: O(1).
- Set or clear a key: O(1).
- Iterate over all set keys: O(U/w + r), depending on word scanning and the number of set bits r.
- Memory: O(U) bits, or O(U/w) machine words.

Bitsets are especially useful when you need membership, intersection, union, difference, or set cardinality on a small-to-medium universe. AND/OR/XOR operations can process w keys in a single machine-word operation.

## 5. Example: Set Intersection and Union with a Bitset

Suppose the key universe consists of numbers from 0 to 7. Two sets:

- A={0, 2, 3, 6}
- B={1, 2, 3, 7}

8-bit representation, where bit i corresponds to key i:

~~~text
A = 0 1 0 0 1 1 0 1  (read from bit 7 down to bit 0)
B = 1 0 0 0 1 1 1 0

A AND B -> bits 2 and 3: intersection {2, 3}
A OR  B -> bits 0,1,2,3,6,7: union {0,1,2,3,6,7}
A XOR B -> bits in only one set: {0,1,6,7}
~~~

If the bitset spans multiple words, perform AND/OR/XOR across each corresponding pair of words. The cost of a set operation is O(ceil(U/w)) machine words, instead of O(U) per-key checks.

## 6. When to Use an Array, Bitset, or Hash Table?

The choice depends on U, n, and the operations required.

| Structure | Primary Memory | Membership | Value Storage | Strengths |
|---|---:|---:|---:|---|
| Direct-address array | O(U) slots | O(1) | Yes | Direct access, worst-case O(1) |
| Bitset | O(U) bits | O(1) | No, state only | Very compact; word-level set operations |
| Hash table | O(n) expected | O(1) expected | Yes | Fits large/sparse universes |
| Balanced search tree | O(n) | O(log n) worst-case | Yes | Ordered; min/max/range queries |

### Quick Selection Rules

- U is small, dense, and direct access is needed: use a direct-address array.
- U is moderate and only membership or set operations are needed: use a bitset.
- U is huge or unknown beforehand and n is small: use a hash table.
- Ordered traversal or range queries are needed: use a balanced search tree.
- Discrete universe known in advance: consider coordinate compression to turn keys into dense indices.

Do not choose direct addressing just because keys are integers. What matters is whether the key universe span is small enough relative to the element count and memory budget.

## 7. What Is Machine Word Size?

A **machine word** is the unit of data that a processor architecture can manipulate naturally in a single set of instructions. Its width is usually stated as w bits. Modern systems commonly use 32-bit or 64-bit architectures, but you must not assume every integer type in a program has a width equal to the machine word.

Distinguish between:

- The CPU/architecture word width.
- The width of a specific integer type such as int, long, uint32_t, or uint64_t.
- Pointer width and size-representing types such as size_t.

They may be related, but they are not necessarily equal. For example, on a 64-bit system, `int` in C/C++ is often still 32 bits, while pointers are usually 64 bits. To know the width of a specific type, check the type specification or use `sizeof(T) * CHAR_BIT` in C/C++.

### How Many Patterns Can a w-Bit Word Represent?

Each bit has two states: 0 or 1. Thus, w bits have:

\[
2^w
\]

distinct bit patterns.

Examples:

| Width | Number of Bit Patterns |
|---:|---:|
| 8 bits | 256 |
| 16 bits | 65,536 |
| 32 bits | 4,294,967,296 |
| 64 bits | \(2^{64}\) |

Bit patterns themselves do not state whether they represent negative or non-negative numbers. The interpretation depends on the data type.

## 8. Unsigned and Signed Integers

### Unsigned w-Bit

Unsigned integers use all bit patterns to represent numbers from 0 to:

\[
0\ldots 2^w-1.
\]

For uint8, the range is 0..255. For uint16, the range is 0..65,535.

### Signed w-Bit in Two's Complement

On platforms using *two's complement* representation, a w-bit signed integer represents:

\[
-2^{w-1}\ldots 2^{w-1}-1.
\]

For int8, the range is −128..127. For int32, the range is −2,147,483,648..2,147,483,647.

| Illustrative Type | Value Range |
|---|---|
| unsigned 8-bit | 0..255 |
| signed 8-bit | −128..127 |
| unsigned 16-bit | 0..65,535 |
| signed 16-bit | −32,768..32,767 |
| unsigned 32-bit | 0..4,294,967,295 |
| signed 32-bit | −2,147,483,648..2,147,483,647 |

These are the ranges for types with the exact stated width. Do not infer width from the name `int` if the language or platform does not guarantee it.

### Example of Reading a Bit Pattern

With 8 bits:

~~~text
Bit pattern:            1111 1111

Unsigned:               255
Two's complement signed: -1
~~~

The same bit pattern has different values depending on the interpreting type.

## 9. Overflow and Modulo Arithmetic

For w-bit unsigned integers, addition results stay within w bits, equivalent to taking modulo \(2^w\):

\[
(a+b)\bmod 2^w.
\]

Example with uint8:

\[
250+10=260\equiv4\pmod{256}.
\]

The result stored in uint8 is 4.

For signed integers, you must not assume overflow wraps around like unsigned integers. In C and C++, signed integer overflow is *undefined behavior*. The compiler may optimize under the assumption that signed overflow never happens. Other languages have their own rules; follow the language specification.

### Why Does This Matter for Key Universes?

Suppose we need to compute:

\[
U=H-L+1.
\]

If L is a very small negative number and H is a very large positive number, H−L can exceed the representable range of the type in use. U could then become negative, unexpectedly small, or trigger undefined behavior, resulting in an incorrect array allocation.

Similarly, the offset:

\[
offset=key-L
\]

can also overflow before being used as an index, even when key lies in the valid range.

### Dangerous Example with int64

If L is the minimum value of int64 and H is the maximum value of int64, the span to represent is \(2^{64}\) positions. That value cannot fit in int64, and an array of that many slots cannot be practically allocated on ordinary systems.

Therefore, universe checking is not merely comparing key. We must compute U and offset using a sufficiently wide type or checked arithmetic, then verify that U fits allocation limits and the index type.

## 10. Computing Offsets and Universe Size Safely

A safe sequence when mapping keys into an array:

1. Validate that key belongs to [L,H].
2. Compute U=H−L+1 using a sufficiently wide type or checked arithmetic.
3. Verify that U is positive and does not exceed allocation limits.
4. Compute offset=key−L using a sufficiently wide type.
5. Verify \(0\le offset<U\).
6. Convert offset to the array index type after verifying it is representable.

In C/C++, a wider type can be used where supported by the platform, such as `__int128` on some compilers, or overflow-checking functions/pre-operation range checks. Never assume `long` is always wider than `int`; these type widths depend on the ABI and platform.

### Practical Rules

- Do not compute H−L before verifying the subtraction is representable.
- Do not cast a negative number to an unsigned type to "fix" an index; conversion can produce a huge unsigned value.
- Do not allocate by U before checking U and the multiplication U×sizeof(T).
- If the universe is too wide for direct addressing, switch data structures instead of forcing an allocation.

## 11. Bit Shifts and Masks by Word Width

Bitsets commonly use shifts and masks to manipulate a single bit. For a w-bit word, valid bit indices are:

\[
0\le b<w.
\]

Mask with bit b set:

\[
mask=1\ll b.
\]

When testing, setting, or clearing a bit:

- Test: `word & mask`.
- Set: `word |= mask`.
- Clear: `word &= ~mask`.

### Common Shift Mistakes

In C/C++:

- The shift count must be strictly less than the width of the left-hand type.
- Shifting an `int` literal may not be wide enough for high bits.
- Shifting into the sign bit of a signed integer can cause undefined behavior.
- Using the wrong mask type can drop high bits or produce unintended results.

For example, if you need bit 40 of a 64-bit word, an expression using an `int` literal `1` can be wrong or invalid. Use a sufficiently wide unsigned type, such as `UINT64_C(1) << b`, and ensure b<64.

### Partially Used Final Word in a Bitset

If U is not divisible by w, the final word has only U mod w valid bits. Unused trailing bits must be kept at 0 or ignored during traversal. Otherwise, out-of-universe bits may be mistaken for valid keys.

For example, U=70 with w=64 requires two words. The first word uses all 64 bits; the second word uses only the lowest 6 bits. The remaining 58 high bits do not represent any key.

## 12. Implementing a Direct-Address Map in Python

Python has arbitrary-precision integers, so computing key−lower does not overflow at a fixed width like int32 or int64. The following example still checks universe bounds before array access and uses a dedicated sentinel to distinguish empty slots from a valid `None` value.

~~~python
_MISSING = object()


class DirectAddressMap:
    def __init__(self, lower, upper):
        if not isinstance(lower, int) or isinstance(lower, bool):
            raise TypeError("lower must be an integer")
        if not isinstance(upper, int) or isinstance(upper, bool):
            raise TypeError("upper must be an integer")
        if upper < lower:
            raise ValueError("upper must be >= lower")

        self.lower = lower
        self.upper = upper
        self.size = upper - lower + 1
        self.values = [_MISSING] * self.size

    def _index(self, key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")
        if key < self.lower or key > self.upper:
            raise KeyError("key outside the configured universe")
        return key - self.lower

    def set(self, key, value):
        self.values[self._index(key)] = value

    def get(self, key, default=_MISSING):
        value = self.values[self._index(key)]
        if value is _MISSING:
            if default is _MISSING:
                raise KeyError(key)
            return default
        return value

    def contains(self, key):
        return self.values[self._index(key)] is not _MISSING

    def delete(self, key):
        index = self._index(key)
        if self.values[index] is _MISSING:
            return False
        self.values[index] = _MISSING
        return True


table = DirectAddressMap(lower=-20, upper=35)
table.set(-20, "first")
table.set(7, None)

assert table.get(-20) == "first"
assert table.contains(7) is True
assert table.get(7) is None
assert table.contains(8) is False
assert table.delete(-20) is True
assert table.delete(-20) is False
~~~

### Limitations of This Example

The `values` list has exactly U positions. If U is very large, initialization and memory will be expensive even if only a few keys are added. Python does not experience integer overflow in subtraction, but memory limits and container size limits still apply.

## 13. Implementing a Bitset Over w-Bit Words

The following example simulates a bitset composed of words with configurable width. Each element in the Python list is an integer, but we always bound its value with `word_mask` to simulate w bits.

~~~python
class IntegerUniverseBitSet:
    def __init__(self, lower, upper, word_bits=64):
        if not isinstance(lower, int) or isinstance(lower, bool):
            raise TypeError("lower must be an integer")
        if not isinstance(upper, int) or isinstance(upper, bool):
            raise TypeError("upper must be an integer")
        if upper < lower:
            raise ValueError("upper must be >= lower")
        if not isinstance(word_bits, int) or isinstance(word_bits, bool):
            raise TypeError("word_bits must be an integer")
        if word_bits <= 0:
            raise ValueError("word_bits must be positive")

        self.lower = lower
        self.upper = upper
        self.size = upper - lower + 1
        self.word_bits = word_bits
        self.word_mask = (1 << word_bits) - 1
        word_count = (self.size + word_bits - 1) // word_bits
        self.words = [0] * word_count

    def _location(self, key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")
        if key < self.lower or key > self.upper:
            raise KeyError("key outside the configured universe")

        offset = key - self.lower
        word_index, bit_index = divmod(offset, self.word_bits)
        return word_index, bit_index

    def add(self, key):
        word_index, bit_index = self._location(key)
        mask = 1 << bit_index
        self.words[word_index] = (
            self.words[word_index] | mask
        ) & self.word_mask

    def contains(self, key):
        word_index, bit_index = self._location(key)
        mask = 1 << bit_index
        return bool(self.words[word_index] & mask)

    def discard(self, key):
        word_index, bit_index = self._location(key)
        mask = 1 << bit_index
        self.words[word_index] &= self.word_mask ^ mask


bits = IntegerUniverseBitSet(lower=-10, upper=80, word_bits=64)
bits.add(-10)
bits.add(0)
bits.add(80)

assert bits.contains(-10)
assert bits.contains(0)
assert bits.contains(80)
assert not bits.contains(1)

bits.discard(0)
assert not bits.contains(0)
assert bits.contains(-10)
~~~

The list has \(\lceil U/w\rceil\) elements. Algorithmically, each word holds at most w bits. However, a Python `int` is an arbitrary-precision integer object and a `list` stores references with object overhead; this example illustrates word partitioning, not a guarantee that physical memory equals U bits. In programs requiring a genuinely packed bitmap, use a `bytearray` or a platform-appropriate fixed-width integer array.

## 14. Coordinate Compression for Discrete Universes

If the valid keys are known in advance but scattered, we can sort the distinct keys and map each key to its rank:

~~~text
Original keys:     2      7      100      9000
Compressed index:  0      1       2         3
~~~

Then, instead of allocating across a span of 8999, we only need four positions. This is **coordinate compression**.

Coordinate compression is useful when:

- The discrete key set is known beforehand or can be collected upfront.
- You want to use an array, Fenwick tree, or segment tree over those keys.
- You need to preserve key ordering after compression.

The compressed mapping preserves ordering, but does not preserve arithmetic distances. For example, keys 7 and 100 become adjacent indices even though their original difference is 93. Therefore, compressed index differences cannot replace original key differences in distance or interval-length calculations.

If a new key appears outside the compressed list, the mapping must be rebuilt or another dynamic structure must be used.

## 15. When Is a Finite Key Universe No Longer Useful?

Being mathematically finite does not mean a universe can be allocated directly. A 64-bit universe is finite yet has \(2^{64}\) unsigned patterns; creating an array with that many positions is impossible.

Choose a structure based on these questions:

1. Is U small enough to allocate U slots or U bits?
2. Is n close to U, or only a tiny fraction?
3. Does the key set change dynamically, or is it fully known beforehand?
4. Do we need to store values per key, or only check membership?
5. Do we need ordering, min/max, or range queries?
6. Can the integer type used for offsets and sizes represent the results?

| Scenario | Typically Suitable Structure |
|---|---|
| Small universe, nearly all keys may appear | Direct addressing |
| Moderate universe, membership or set operations | Bitset |
| Huge universe, sparse data | Hash table |
| Ordering and range queries needed | Balanced search tree |
| Discrete keys known in advance | Coordinate compression + array/tree |
| Very wide integer universe with digit/byte-level operations | Radix-based structure, if workload fits |

## 16. Common Pitfalls

1. **Confusing n with U:** having few stored keys does not mean the universe span is small.
2. **Forgetting to subtract L:** negative keys or universes not starting at 0 can produce wrong indices.
3. **Skipping out-of-universe checks:** can cause out-of-bounds array accesses.
4. **Computing H−L+1 in too narrow a type:** the universe size calculation can overflow before allocation.
5. **Computing key−L in an insufficiently wide signed type:** the offset can overflow even when key is valid.
6. **Assuming `int` is always 32-bit or 64-bit:** width depends on language and platform.
7. **Confusing pointer width with `int` width:** the two types can differ.
8. **Assuming signed overflow wraps around:** in C/C++, signed overflow is undefined behavior.
9. **Using an `int` literal `1` to form high bits:** shifts can exceed type width or hit the sign bit.
10. **Shifting by a count greater than or equal to the word width:** invalid behavior in C/C++.
11. **Forgetting trailing bits in the final word:** out-of-universe bits may be treated as valid keys.
12. **Using a bitset to store multiple values per key:** a bitset only represents presence state, not payloads.
13. **Using direct addressing for an extremely sparse universe:** memory scales with U, not n.
14. **Compressing coordinates and treating index differences as key differences:** compression preserves order, not distance.
15. **Treating Python examples as fixed-width machine representations:** Python `int` has arbitrary precision; masking must be simulated if w-bit semantics are needed.

## 17. Self-Check Exercises

**Question 1.** How many values are in the closed integer key universe from −15 to 24?

**Question 2.** With L=−15, which index does key=6 map to in a direct-address array?

**Question 3.** A set has n=100 keys in the universe [0, 10⁹]. Why is direct addressing usually unsuitable?

**Question 4.** How many words does a bitset for U=1000 keys with w=64 require?

**Question 5.** With w=8, what values are in the unsigned range? What values are in the two's complement signed range?

**Question 6.** What values does the same bit pattern 11111111 represent under unsigned 8-bit and two's complement signed 8-bit?

**Question 7.** Why should you not assume signed overflow wraps modulo \(2^w\) in C/C++?

**Question 8.** Why can computing H−L+1 be dangerous even when both L and H are valid integers?

**Question 9.** If U=70 and w=64, how many bits in the final word belong to the universe?

**Question 10.** When does a bitset save memory compared to a direct-address array?

**Question 11.** Which property of key order does coordinate compression preserve, and which distance property does it lose?

**Question 12.** Must an `int` type on a 64-bit machine necessarily be 64-bit? Explain.

### Answer Key

1. \(24-(-15)+1=40\).
2. \(6-(-15)=21\).
3. U is over one billion while there are only 100 keys; the array would have to allocate over one billion slots.
4. \(\lceil1000/64\rceil=16\) words.
5. Unsigned 8-bit: 0..255; two's complement signed 8-bit: −128..127.
6. Unsigned is 255; two's complement signed is −1.
7. C/C++ specifies signed overflow as undefined behavior; wraparound cannot be relied upon.
8. The difference H−L or adding 1 can exceed the result type's range and overflow before creating the array size.
9. The lowest 6 bits of the second word; the remaining 58 bits are outside the universe.
10. When only presence/absence state is needed; a bitset uses roughly U bits, whereas a value array requires one slot/payload per key.
11. It preserves the relative order of the compressed keys; it loses the arithmetic distances between them.
12. No. On many 64-bit ABIs, `int` remains 32-bit; the specific type width must be checked.

## Key Takeaways

A finite key universe is the set of valid key values. For a contiguous integer universe [L,H], size U=H−L+1; direct addressing maps key to index=key−L and requires O(U) slots. Bounds must be checked and U/offset computed in a sufficiently wide type before allocation or access.

A bitset uses U bits, equivalent to \(\lceil U/w\rceil\) w-bit words. It suits membership and set operations; a direct-address array suits storing values by key. Hash tables suit large/sparse universes, balanced trees suit ordered queries, and coordinate compression turns known discrete key sets into dense indices.

A w-bit word has \(2^w\) patterns. Unsigned represents 0..\(2^w-1\); two's complement signed represents −\(2^{w-1}\)..\(2^{w-1}-1\). The width of `int` does not necessarily match the architecture width. In C/C++, unsigned wraps modulo \(2^w\), whereas signed overflow is undefined behavior; shifts must stay within the type's width limits.
