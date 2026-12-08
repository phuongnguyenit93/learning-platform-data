# Compact Representations

## Variable-Length Integer Encoding and Delta Coding

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to represent and organize data using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Each structure has its own invariants, operations, and time/space costs. Therefore, choosing the right structure also depends on how the data is stored: a sequence of integers can occupy many bytes if every element uses the same width, even when most values are very small.

Variable-length integer encoding and delta coding help reduce the amount of data that needs to be stored or transmitted. They are particularly useful for sorted sequences, identifiers, file offsets, timestamps, and graph adjacency lists. In return, decoding and random access can become more complex. To use them properly, we must understand the byte format, sequence invariants, and resulting overhead.

## 1. Two Ideas to Distinguish

**Variable-length integer encoding** (commonly called *varint*) represents an integer using a number of bytes that depends on its magnitude. Small numbers use fewer bytes; large numbers use more bytes. The logical value does not change.

**Delta coding** (or difference coding) turns a sequence of numbers into the initial value and the differences between consecutive elements. If the sequence grows slowly, the differences are often much smaller than the original values.

The two techniques can be combined: first transform a sorted sequence into gaps, then encode each gap as a varint. We should also distinguish *delta coding* from **Elias delta code**. Elias delta is a prefix code for encoding a positive integer; by itself, it does not transform a sequence into consecutive differences.

## 2. Variable-Length Integer Encoding

### 2.1. Base-128 Varint

A common varint format splits an unsigned integer into 7-bit groups. Each group is placed in one byte:

- The low 7 bits hold the group's data.
- The highest bit (bit 7, mask `0x80`) is the continuation bit. It is `1` if another byte follows and `0` if this is the final byte.
- The least significant group is written first. This is the group order of LEB128-style varints, not the big-endian byte order commonly seen in some fixed-width integer formats.

For example, the number `300` has binary form `100101100`. Splitting from right to left into 7-bit groups:

| Group | 7 Data Bits | Continuation Bit | Byte |
|---|---|---:|---|
| First group | `0101100` (44) | 1 | `10101100` = `0xAC` |
| Last group | `0000010` (2) | 0 | `00000010` = `0x02` |

Thus, the varint for `300` is the two bytes `AC 02`. When decoding, take `0xAC & 0x7F = 44`, then take `0x02 & 0x7F = 2` and left-shift the second group by 7 bits:

\[
44 + (2 \ll 7) = 44 + 256 = 300.
\]

A larger example: `624485` is encoded as `E5 8E 26`. Each byte contributes 7 data bits; the continuation bit tells the decoder whether to keep reading or whether it has reached the end of the number.

For an unsigned integer `n`, the number of bytes required is:

\[
\max\left(1,\left\lceil\frac{\operatorname{bit\_length}(n)}{7}\right\rceil\right).
\]

Hence, one byte represents values from `0` to `127`; two bytes represent up to `2^14 - 1`. For a 64-bit unsigned integer, at most 10 bytes are needed. In the 10th byte, only one valid data bit remains, so the decoder must check for overflow rather than accepting arbitrary byte sequences with continuation bits.

### 2.2. Encoding and Decoding

Procedure to encode an unsigned integer:

1. Extract the low 7 bits by ANDing with `0x7F`.
2. If the remainder after right-shifting by 7 bits is still non-zero, set the continuation bit and write the byte.
3. Repeat with the remainder.
4. Write the final group with the continuation bit set to 0.

When decoding, read byte by byte, extract the 7 data bits, shift that group according to its position, and OR it into the result. Stop when encountering a byte with continuation bit 0.

```python
def encode_uvarint(value: int, max_bits: int = 64) -> bytes:
    """Encode an unsigned integer up to max_bits, least-significant group first."""
    if max_bits < 1:
        raise ValueError("max_bits must be positive")
    if value < 0:
        raise ValueError("uvarint only accepts non-negative integers")
    if value >= (1 << max_bits):
        raise OverflowError("value exceeds bit limit")

    encoded = bytearray()
    while value >= 0x80:
        encoded.append((value & 0x7F) | 0x80)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def decode_uvarint(data: bytes, offset: int = 0, max_bits: int = 64):
    """Return (value, next byte position), checking for malformed data."""
    if max_bits < 1 or offset < 0:
        raise ValueError("invalid max_bits or offset")

    value = 0
    max_bytes = (max_bits + 6) // 7

    for group in range(max_bytes):
        if offset >= len(data):
            raise ValueError("truncated varint")

        byte = data[offset]
        offset += 1
        payload = byte & 0x7F
        remaining_bits = max_bits - 7 * group

        if payload >= (1 << remaining_bits):
            raise OverflowError("value exceeds bit limit")
        if group > 0 and payload == 0 and (byte & 0x80) == 0:
            raise ValueError("non-canonical varint representation")

        value |= payload << (7 * group)
        if (byte & 0x80) == 0:
            return value, offset

    raise OverflowError("varint has too many bytes or lacks a terminating byte")
```

The decode function takes `offset` so multiple consecutive numbers can be read from the same byte buffer. The return value includes both the decoded integer and the start position of the next number. A decoder must also handle incomplete data, values exceeding the bit limit, and overlong representations. These checks are important when reading files or packets produced by external sources.

### 2.3. Signed Integers

The basic varint above is for unsigned integers. If applied directly to negative numbers in 64-bit two's complement representation, a negative number can require all 10 bytes even when its magnitude is small. A common way to handle this is **ZigZag encoding**: mapping signed integers to unsigned integers so that numbers near 0, on both sides, have small codes.

For an integer `x`:

\[
Z(x)=\begin{cases}
2x & x\geq 0,\\
-2x-1 & x<0.
\end{cases}
\]

The first few values:

| Signed Number | ZigZag Value |
|---:|---:|
| 0 | 0 |
| -1 | 1 |
| 1 | 2 |
| -2 | 3 |
| 2 | 4 |

Decode an unsigned integer `u` by `u // 2` if `u` is even, or `-(u // 2) - 1` if `u` is odd.

```python
def zigzag_encode(value: int) -> int:
    return 2 * value if value >= 0 else -2 * value - 1


def zigzag_decode(value: int) -> int:
    if value < 0:
        raise ValueError("ZigZag value must be non-negative")
    return value // 2 if value % 2 == 0 else -(value // 2) - 1


def encode_svarint(value: int) -> bytes:
    return encode_uvarint(zigzag_encode(value))
```

ZigZag is only the mapping step; the byte encoding is still handled by varint. When using an existing format, verify whether it specifies signed integers using ZigZag, two's complement, or another convention. Decoding cannot succeed if the two sides choose different conventions.

## 3. Delta Coding for Sequences

### 3.1. From Absolute Values to Gaps

Given a non-decreasing sequence:

\[
x_0, x_1, \ldots, x_{n-1}.
\]

Delta coding stores the first element and the differences between consecutive elements:

\[
d_0=x_0,\qquad d_i=x_i-x_{i-1}\quad (i\geq 1).
\]

Example:

| Position | Original Sequence `x` | Delta Sequence `d` |
|---:|---:|---:|
| 0 | 100 | 100 (initial value) |
| 1 | 103 | 3 |
| 2 | 109 | 6 |
| 3 | 110 | 1 |
| 4 | 130 | 20 |

The sequence `[100, 103, 109, 110, 130]` becomes `[100, 3, 6, 1, 20]`. Reconstruct by prefix sum:

\[
x_i=\sum_{j=0}^{i}d_j.
\]

If elements are strictly increasing, every difference after the first element is positive. If the sequence is only non-decreasing, a difference can be 0 when two consecutive elements are equal. If the sequence is unsorted, differences can be negative; in that case, signed difference encoding such as ZigZag before varint is needed.

### 3.2. Combining Delta Coding with Varint

After producing the delta sequence, encode each number with varint. In the example above, `100`, `3`, `6`, `1`, and `20` are all less than `128`, so each uses one byte. In total, 5 bytes are needed for the encoded values. Storing the 5 original values as fixed 32-bit integers requires 20 bytes, excluding storage format overhead.

```python
def encode_sorted_nonnegative(values) -> bytes:
    """Encode a non-negative, non-decreasing sequence: first value + differences."""
    iterator = iter(values)
    try:
        previous = next(iterator)
    except StopIteration:
        return b""

    if previous < 0:
        raise ValueError("values must be non-negative")

    encoded = bytearray(encode_uvarint(previous))
    for current in iterator:
        gap = current - previous
        if gap < 0:
            raise ValueError("input sequence must be sorted non-decreasingly")
        encoded.extend(encode_uvarint(gap))
        previous = current
    return bytes(encoded)


def decode_sorted_nonnegative(data: bytes) -> list[int]:
    """Reconstruct a sequence encoded with an initial value and non-negative differences."""
    if not data:
        return []

    current, offset = decode_uvarint(data)
    values = [current]
    while offset < len(data):
        gap, offset = decode_uvarint(data, offset)
        current += gap
        values.append(current)
    return values


original = [100, 103, 109, 110, 130]
packed = encode_sorted_nonnegative(original)
assert decode_sorted_nonnegative(packed) == original
```

The example function assumes the input is a non-negative, non-decreasing integer sequence. Ordering validation is part of the function's contract: if the input violates the condition, encoding must raise an error rather than silently producing data that cannot be decoded under this rule. In real applications, we also need to store the element count or block boundaries if the file format does not provide that information elsewhere.

### 3.3. When Is Delta Coding Useful?

This technique works well when consecutive values are close together. A steadily increasing list of IDs, file byte offsets, event sequence numbers, or sorted timestamps typically has small gaps. When small gaps are encoded with varint, many elements require only one byte.

If values are sparsely distributed, gaps can be large and require multiple bytes. In that case, delta coding may not yield significant savings, and can even add overhead if indices or checkpoints must be stored. For sequences varying around a linear trend, **delta-of-delta** coding can be applied further. This suits some regular timestamp series, though data distribution and negative-number encoding rules must be evaluated.

## 4. Elias Delta Code: A Concept with a Similar Name

Elias delta code is also a variable-length code for positive integers, but it works differently from delta coding of a sequence. For a positive integer `n`:

1. Write `n` in binary and let `L` be the number of bits in that representation.
2. Encode `L` using Elias gamma code.
3. Drop the leading `1` bit of the binary representation of `n`, and append the remainder after the code for `L`.

For example, `n = 13` has binary form `1101`, so `L = 4`. The Elias gamma code of `4` is `00100`. Dropping the leading `1` bit of `1101` leaves `101`; concatenating the two parts gives the Elias delta code `00100101`.

Elias delta code is useful in some integer encoders used for data compression, such as when encoding gaps produced from an increasing list. However, Elias delta code itself does not perform subtraction between consecutive elements. When reading technical documentation, check the context to see whether "delta" refers to sequence differencing or the name of a specific prefix code.

## 5. Impact on Data Structures and Access Operations

Compact representations can reduce memory, but they change how data is manipulated:

- **Sorted arrays or ID lists:** delta coding combined with varint fits well when sequential reads are common and gaps are small. A classic example is the list of document IDs containing a keyword in a search engine.
- **Graph adjacency lists:** if neighbor IDs are stored in increasing order, gaps between IDs can be encoded. The list must be decoded when an algorithm traverses edges.
- **File indices and positions:** increasing offsets can be stored as gaps. A checkpoint table helps locate a position near the element to read.
- **Hash tables or random-update structures:** variable-length varints mean that the positions of subsequent records can shift when a value needs more or fewer bytes. Therefore, structures needing in-place updates are usually better served by fixed-width fields or blocks with their own size management.

A fixed-width integer array allows direct address calculation for the `i`-th element using a formula based on index and element size. With varint, earlier bytes must be scanned or an offset table is needed to find element boundaries. With delta coding, recovering `x_i` requires summing differences from the nearest base value.

Access cost can be reduced by partitioning the sequence into blocks. Each block stores an absolute value as a **checkpoint**, followed by the differences within the block. To read the `i`-th element, locate the block containing it, take the block's base value, and decode at most the remaining elements in that block. Small blocks allow faster access but require more checkpoints; large blocks save auxiliary memory but require more decoding steps.

## 6. Time and Space Complexity

Let `k` be the number of varint bytes for an integer. For an unsigned integer `n`, `k` grows with the bit length of `n`, approximately `ceil(bit_length(n) / 7)` and at least 1.

| Operation | Time | Auxiliary Memory / Storage |
|---|---|---|
| Encode one integer with varint | `O(k)` | `O(k)` output bytes; `O(1)` auxiliary if streamed |
| Decode one integer with varint | `O(k)` | `O(1)` auxiliary |
| Encode an `n`-element sequence with delta + varint | `O(n + total output bytes)` | Output proportional to encoded bytes; streamable |
| Decode the entire sequence | `O(n + total input bytes)` | `O(n)` if retaining reconstructed sequence; `O(1)` auxiliary if yielding elements one by one |
| Access the `i`-th element without checkpoints | `O(i)` difference decodes when starting from the beginning | `O(1)` auxiliary |
| Access with a checkpoint every `B` elements | `O(B)` decodes after locating the block | About `O(n/B)` checkpoints |

For integers with a fixed maximum width, such as 64 bits, the number of varint bytes is bounded above by 10; hence the cost to encode or decode a single integer is also bounded by a constant under this model. For arbitrary-precision integers, the actual number of byte groups must be considered.

When comparing against fixed-width integers, do not compare only the data bytes. Include checkpoints, offset tables, element counts, memory alignment, decoding cost, and update behavior. A representation that saves disk space can make in-memory access operations slower.

## 7. Common Design Mistakes

1. **Confusing the continuation bit:** in LEB128-style varints, a high bit of `1` means another byte follows; a byte with high bit `0` terminates the number.
2. **Not checking for overflow:** input data may contain too many groups or bits exceeding the width supported by the application. The decoder needs byte and bit limits.
3. **Not handling truncated data:** if the stream ends while the continuation bit is still `1`, the number is incomplete.
4. **Inconsistent signed conventions:** ZigZag, two's complement, and other conventions are not interchangeable.
5. **Applying delta coding to an unsorted sequence:** negative differences violate the assumption that gaps are unsigned. Sort when the problem permits, or use an appropriate signed difference encoding.
6. **Forgetting random access cost:** sequential decoding is compact, but reading an element in the middle may require decoding from the start. Consider checkpoints or independent blocks.
7. **Not defining data boundaries:** when concatenating multiple varints, continuation bits delimit individual numbers, but the format still needs to specify the end of the sequence or the element count.

## 8. How to Choose

Choose varint when the data has many small integers, needs sequential storage or transmission, and byte-by-byte decoding is acceptable. Choose delta coding when the sequence is already ordered and gaps between values are typically small. Combine both when the data characteristics meet both conditions.

If the application needs frequent random access, per-element updates, or direct address calculation, consider fixed-width integers, blocking, checkpoints, or offset tables. For nearly uniform timestamp series, try delta-of-delta; for positive gaps requiring a different prefix code, evaluate Elias gamma or Elias delta. The final decision should rest on real data and measurements of both storage size and read, write, and decode times.

The key point is that a compact representation must preserve the invariants that the data structure relies on. Varint changes the number of bytes needed per integer; delta coding changes the stored values by referencing the preceding element. Understanding these two transformation layers helps us choose storage suited to the problem's operations rather than optimizing byte counts in isolation.
